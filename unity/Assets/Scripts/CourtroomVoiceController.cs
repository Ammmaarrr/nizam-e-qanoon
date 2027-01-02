using System;
using System.Collections;
using System.Diagnostics;
using System.Linq;
using System.Collections.Generic;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Voice is deliberately an input/output adapter: simulation remains the single turn authority.
    public sealed class CourtroomVoiceController : MonoBehaviour, ISpeechAnimationController
    {
        private CourtroomSimulation simulation;
        private CourtroomEventDispatcher dispatcher;
        private CourtroomPresentation presentation;
        private CourtroomAnimationController animations;
        private VoiceConfig config;
        private CourtroomAudioManager audioManager;
        private ISpeechToTextService stt;
        private ITextToSpeechService tts;
        private Func<bool> canCaptureText;
        private AudioClip recording;
        private AudioClip activeSpeechClip;
        private IMicrophoneSource microphone;
        private int recordedSamples, takenSamples;
        private float recordingStartedAt;
        private int transcriptionRequest;
        private readonly Queue<CourtroomEvent> npcSpeechQueue = new Queue<CourtroomEvent>();
        private readonly Stopwatch interactionStopwatch = new Stopwatch();
        public bool IsRecording { get; private set; }
        /// <summary>The player has stopped speaking and the words are being read.</summary>
        public bool IsReading { get; private set; }
        /// <summary>The microphone is open and hearing (it takes a moment after Speak is pressed).</summary>
        public bool IsHearing => IsRecording && recordedSamples > 0;
        public float Level => IsRecording && activity != null ? activity.Level : 0f;
        private SpeechActivity activity;
        private CourtroomTrialController trial;
        public bool IsNpcSpeaking { get; private set; }
        public bool IsSpeechRecognitionConfigured => stt != null;
        public string Transcript { get; private set; }
        public long SttMilliseconds { get; private set; }
        public long TtsMilliseconds { get; private set; }
        public long TotalVoiceMilliseconds { get; private set; }
        public bool IsPlayerTurn => (canCaptureText?.Invoke() ?? (simulation != null && simulation.CanSubmit)) && !IsNpcSpeaking;
        // In a live hearing the player may speak whoever holds the floor (D-431); elsewhere only in their own turn.
        private bool CanSpeak => trial != null ? trial.CanSpeak : IsPlayerTurn;
        public string DevelopmentDiagnostics => $"Mic: {(IsRecording ? "recording" : "idle")} | Turn: {(IsPlayerTurn ? "PLAYER" : "NPC/WAIT")} | Transcript: {(string.IsNullOrWhiteSpace(Transcript) ? "none" : Transcript)}\nSTT: {SttMilliseconds} ms | Backend: {simulation?.LastBackendMilliseconds ?? 0} ms | TTS: {TtsMilliseconds} ms | Total: {TotalVoiceMilliseconds} ms | {Diagnostics}";
        public string Diagnostics { get; private set; } = "Voice: loading configuration";

        public void Initialize(CourtroomSimulation value, CourtroomEventDispatcher eventDispatcher, CourtroomPresentation ui, CourtroomAnimationController animation, CourtroomAudioManager audioManager, Func<bool> trialCanCaptureText = null, CourtroomTrialController liveTrial = null)
        {
            simulation = value; dispatcher = eventDispatcher; presentation = ui; animations = animation; canCaptureText = trialCanCaptureText; trial = liveTrial; config = CourtroomVoiceConfig.Load();
            this.audioManager = audioManager; stt = string.IsNullOrWhiteSpace(config.sttUrl) ? null : new HttpSpeechToTextService(config.sttUrl, config.sttModel, config.timeoutSeconds); tts = string.IsNullOrWhiteSpace(config.ttsUrl) ? null : new HttpTextToSpeechService(config.ttsUrl, config.ttsModel, config.timeoutSeconds);
            Diagnostics = $"Voice: STT {(string.IsNullOrWhiteSpace(config.sttUrl) ? "off" : "configured")}, TTS {(string.IsNullOrWhiteSpace(config.ttsUrl) ? "off" : "configured")}, {config.language}";
            dispatcher.Dispatched += OnCourtroomEvent;
        }

        private void OnDestroy() { if (dispatcher != null) dispatcher.Dispatched -= OnCourtroomEvent; ReleaseRecording(); StopNpcSpeech(); }

        private void OnDisable() { transcriptionRequest++; IsReading = false; ReleaseRecording(); StopNpcSpeech(); VoiceStateChanged?.Invoke(); }

        // Disable and destroy must both abandon in-flight court speech. The audio channel lives on the
        // shared CourtroomAudioManager, so a coroutine stopped by deactivation would otherwise leave it
        // playing with IsNpcSpeaking stuck true, permanently blocking the player's turn on re-enable.
        private void StopNpcSpeech()
        {
            npcSpeechQueue.Clear();
            ReleaseSpeechClip();
            Discard(prefetchedPiece); prefetchedPiece = null; prefetchedEvent = null;
            IsNpcSpeaking = false;
            if (interactionStopwatch.IsRunning) interactionStopwatch.Stop();
        }

        private void Update()
        {
            if (!IsRecording) return;
            if (!CanSpeak)
            {
                transcriptionRequest++; ReleaseRecording(); presentation?.EndDictation(null);
                VoiceStateChanged?.Invoke();
                presentation?.SetVoiceStatus("Recording cancelled because the court's turn changed.");
                return;
            }
            if (microphone == null) return;
            ObserveRecording(microphone.Position, microphone.Running, Time.realtimeSinceStartup - recordingStartedAt);
            if (IsRecording) Listen();
        }

        private void ObserveRecording(int position, bool deviceRecording, float elapsed)
        {
            recordedSamples = Mathf.Max(recordedSamples, position);
            if (deviceRecording || recording == null) return;
            if (recordedSamples > 0 || elapsed >= recording.length)
                EndRecording(recordedSamples > 0 && elapsed >= recording.length ? recording.samples : recordedSamples);
        }

        // ---- speaking to the court (D-431) ----------------------------------------------------------------------------
        // The words appear while they are spoken. A pause sends what was said to be read, so by the time the player has
        // plainly finished the reading is usually back; a reading overtaken by more speech is dropped, or kept as one part of
        // a long submission. Holding the key keeps the microphone open through any pause; pressing it once does not.
        public const float PauseToRead = .45f, CallEnds = 1.1f, QuestionEnds = 1.6f, ClosingEnds = 2.8f, NothingSaid = 9f;
        private const float PartKept = 8f; // seconds after which a pause closes one part of a long submission
        private sealed class Reading { public int From, To, SpeechEnd; public bool Partial, Done; public SpeechText Heard; public string Error; }
        private readonly List<Reading> parts = new List<Reading>();
        private Reading atPause, partial;
        private int partFrom; private float nextPartial, partialEvery; private string spokenLanguage; private bool held;
        private bool awaitingGround; private static bool readHere;

        /// <summary>auto, en or ur: what the player set under Settings.</summary>
        public const string LanguageKey = "NizamEQanoon.SpeechLanguage", SendKey = "NizamEQanoon.SpeakAndSend";
        private static string LanguageSetting { get { var set = PlayerPrefs.GetString(LanguageKey, "auto"); return set == "en" || set == "ur" ? set : "auto"; } }
        /// <summary>Played in the microphone's place when set, once (the automated player and the tests).</summary>
        public static float[] RecordedInstead;

        public event Action VoiceStateChanged;
        public void ToggleRecording() { if (IsRecording) EndRecording(); else BeginRecording(); }
        /// <summary>The key was held down rather than pressed: the microphone stays open until it is let go.</summary>
        public void Hold() { if (IsRecording) held = true; }
        public void LetGo() { if (IsRecording && held) EndRecording(); }
        public bool IsHeld => held;

        private void BeginRecording(bool forGround = false) { if (isActiveAndEnabled) StartCoroutine(BeginRecordingWhenPermitted(forGround)); }
        private IEnumerator BeginRecordingWhenPermitted(bool forGround)
        {
            if (IsRecording) yield break;
            if (IsReading) { transcriptionRequest++; IsReading = false; } // speaking again replaces what was being read
            if (!CanSpeak) { presentation.SetVoiceStatus(trial == null ? "Select Ask witness question or Submit closing before using voice input." : "There is nothing to say to the court at this stage."); yield break; }
            if (stt == null) { presentation.SetVoiceStatus("Speech recognition is not configured. Type your submission instead."); yield break; }
#if UNITY_ANDROID || UNITY_IOS || UNITY_WEBGL
            if (!Application.HasUserAuthorization(UserAuthorization.Microphone))
            {
                yield return Application.RequestUserAuthorization(UserAuthorization.Microphone);
                if (!Application.HasUserAuthorization(UserAuthorization.Microphone)) { presentation.SetVoiceStatus("Microphone permission was not granted. You can type your response instead."); yield break; }
            }
#endif
            if (!isActiveAndEnabled || IsRecording || !CanSpeak) yield break;
            if (RecordedInstead != null) { microphone = new RecordedMicrophone(RecordedInstead); RecordedInstead = null; }
            else
            {
                var devices = Microphone.devices;
                if (devices == null || devices.Length == 0) { presentation.SetVoiceStatus("No microphone was found. Check microphone permission, then try again."); yield break; }
                microphone = new DeviceMicrophone(devices[0]);
            }
            // The device can vanish between the question above and here, and opening it then throws.
            try { recording = microphone.Open(config.recordingSeconds); }
            catch (Exception exception) { recording = null; Diagnostics = $"The microphone did not open: {exception.Message}"; }
            IsRecording = recording != null;
            if (!IsRecording) microphone = null;
            recordedSamples = takenSamples = partFrom = 0; recordingStartedAt = Time.realtimeSinceStartup;
            activity = new SpeechActivity(); parts.Clear(); atPause = partial = null; held = false; spokenLanguage = LanguageSetting; awaitingGround = forGround;
            // Read on this machine, a short call is quicker with no reading made before it is finished.
            nextPartial = readHere ? 2.6f : 1f; partialEvery = .7f;
            transcriptionRequest++;
            interactionStopwatch.Reset(); interactionStopwatch.Start();
            if (IsRecording) { audioManager?.LowerVoice(true); presentation.BeginDictation(); }
            VoiceStateChanged?.Invoke();
            presentation.SetVoiceStatus(IsRecording ? "Opening the microphone…" : "Could not start the microphone. Check permission and try again.");
        }

        private void ReleaseRecording()
        {
            if (IsRecording) { microphone?.Close(); audioManager?.LowerVoice(false); }
            IsRecording = false; held = false;
            microphone = null;
            recordedSamples = 0;
            if (recording != null) Destroy(recording);
            recording = null;
        }

        private void Listen()
        {
            var fresh = recordedSamples - takenSamples;
            if (fresh > 0)
            {
                if (takenSamples == 0) presentation.SetVoiceStatus(awaitingGround ? "On what ground, counsel? Say it, or press one." : ListeningStatus);
                var chunk = new float[fresh];
                if (takenSamples + fresh <= recording.samples && recording.GetData(chunk, takenSamples)) activity.Feed(chunk, fresh);
                takenSamples = recordedSamples;
            }
            var open = Time.realtimeSinceStartup - recordingStartedAt;
            if (!activity.HasSpeech)
            {
                if (held || open < (awaitingGround ? 6f : NothingSaid)) return;
                ReleaseRecording(); presentation.EndDictation(null); VoiceStateChanged?.Invoke(); presentation.SetVoiceStatus(awaitingGround ? "No ground was given, so the question stands." : "Nothing was heard. Check the microphone, or type instead.");
                return;
            }
            if (atPause != null && activity.LastSpeech > atPause.SpeechEnd) // counsel went on
            {
                if ((atPause.To - atPause.From) / (float)SpeechActivity.Rate >= PartKept) { parts.Add(atPause); partFrom = atPause.To; partial = null; }
                atPause = null;
            }
            if (atPause == null && activity.Silence >= PauseToRead) atPause = Read(false);
            if (atPause != null && atPause.Done && parts.Count == 0 && Acts(atPause.Heard)) { EndRecording(); return; } // an objection waits for nothing more
            if (atPause == null && activity.Spoken >= 1.2f && (partial == null || partial.Done) && open >= nextPartial && activity.LastSpeech > (partial?.SpeechEnd ?? partFrom))
            {
                partial = Read(true); nextPartial = open + partialEvery;
            }
            if (!held && activity.Silence >= Finished()) EndRecording();
        }

        private static string ListeningStatus => "Listening. Speak in English or Urdu; it stops when you do.";
        private float Finished() => trial != null && trial.CurrentState?.stage == "closing" ? ClosingEnds : activity.Spoken < 2.5f && parts.Count == 0 ? CallEnds : QuestionEnds;
        private bool Acts(SpeechText heard) => heard != null && trial != null && !string.IsNullOrEmpty(heard.call) && heard.call != "OBJECTION" && trial.CanCall(heard.call);

        private Reading Read(bool isPartial)
        {
            const int margin = SpeechActivity.Rate / 4; // a soft first sound is kept, and so is everything after the last loud one
            var from = Mathf.Max(partFrom, activity.HasSpeech ? activity.FirstSpeech - margin : 0); var to = recordedSamples;
            var reading = new Reading { From = from, To = to, SpeechEnd = activity.LastSpeech, Partial = isPartial };
            StartCoroutine(Fetch(ToWav(recording, from, to), reading, transcriptionRequest));
            return reading;
        }

        private IEnumerator Fetch(byte[] wav, Reading reading, int request)
        {
            var stopwatch = Stopwatch.StartNew();
            var ask = new SpeechAsk { Language = spokenLanguage, Partial = reading.Partial, Judge = trial != null && trial.SpeaksAsJudge, Ground = awaitingGround };
            yield return stt.Transcribe(wav, ask, value => reading.Heard = value, value => reading.Error = value);
            reading.Done = true;
            if (request != transcriptionRequest) yield break;
            SttMilliseconds = stopwatch.ElapsedMilliseconds;
            if (reading.Heard == null) yield break;
            // Heard once for certain, the language is told to the later readings of the same speech rather than listened for again.
            if (spokenLanguage == "auto" && !string.IsNullOrEmpty(reading.Heard.language) && reading.To - reading.From >= 2 * SpeechActivity.Rate) spokenLanguage = reading.Heard.language;
            // A reading made on this machine takes a second or more of the same processor the courtroom is drawn with.
            readHere = reading.Heard.engine == "local";
            if (readHere) partialEvery = Mathf.Max(partialEvery, 1.2f + stopwatch.ElapsedMilliseconds / 1000f);
            if (IsRecording && !parts.Contains(reading) && reading.From >= partFrom) presentation.PreviewDictation(Join(reading).TrimEnd('.', '…', ' '));
        }

        private string Join(Reading last) => string.Join(" ", parts.Concat(new[] { last }).Where(part => !string.IsNullOrWhiteSpace(part?.Heard?.text)).Select(part => part.Heard.text));

        private void EndRecording(int samples = -1)
        {
            Reading last = null; var tooShort = true;
            try
            {
                if (samples < 0)
                {
                    samples = Mathf.Max(recordedSamples, microphone?.Position ?? 0);
                    if (samples > 0 && recording != null && Time.realtimeSinceStartup - recordingStartedAt >= recording.length && microphone != null && !microphone.Running) samples = recording.samples;
                }
                recordedSamples = samples;
                if (recording != null && samples >= SpeechActivity.Rate * 3 / 10)
                {
                    tooShort = false;
                    if (activity == null) activity = new SpeechActivity();
                    last = atPause != null && atPause.SpeechEnd >= activity.LastSpeech && atPause.Error == null ? atPause
                        : activity.HasSpeech && activity.LastSpeech <= partFrom ? null : Read(false);
                }
            }
            finally { ReleaseRecording(); }
            if (tooShort) { presentation.EndDictation(null); VoiceStateChanged?.Invoke(); presentation.SetVoiceStatus("That was too short to hear. Press Speak and say it again."); return; }
            IsReading = true; VoiceStateChanged?.Invoke(); presentation.SetVoiceStatus("Reading what you said…");
            StartCoroutine(Deliver(last));
        }

        private IEnumerator Deliver(Reading last)
        {
            var request = transcriptionRequest; var draftRevision = presentation.DraftRevision;
            var said = parts.Concat(new[] { last }).Where(part => part != null).ToArray(); var single = said.Length == 1;
            while (said.Any(part => !part.Done)) yield return null;
            if (request != transcriptionRequest) yield break; // the player spoke again, or the hearing moved on
            IsReading = false; VoiceStateChanged?.Invoke();
            var words = Join(last); var error = said.Select(part => part.Error).FirstOrDefault(value => value != null);
            Transcript = words; Diagnostics = $"STT {SttMilliseconds} ms, {(last ?? said.LastOrDefault())?.Heard?.engine}";
            if (words.Length == 0)
            {
                presentation.EndDictation(null); Diagnostics = $"STT error after {SttMilliseconds} ms: {error}";
                presentation.SetVoiceStatus(error == "empty transcript" || error == null ? "No speech was detected. You can type your response or try Speak again." : "Speech recognition could not reach the service. You can type your response and retry later.");
                yield break;
            }
            var call = single ? said[0].Heard?.call : null;
            if (!string.IsNullOrEmpty(call) && trial != null && trial.Call(call))
            {
                presentation.EndDictation(null);
                if (call == "OBJECTION" && !awaitingGround) BeginRecording(true); // "On what ground?" - and the Court listens for it
                yield break;
            }
            if (presentation.DraftRevision != draftRevision) { Diagnostics = "Late transcript ignored because the draft or turn changed."; presentation.EndDictation(null); yield break; }
            if (!(canCaptureText?.Invoke() ?? IsPlayerTurn)) { presentation.EndDictation(null); presentation.SetVoiceStatus($"Heard “{words}”. {(trial != null && trial.SpeaksAsJudge ? "There is nothing before you to rule on in that way." : "Only an objection can be taken now.")}"); yield break; }
            presentation.EndDictation(words);
            if (PlayerPrefs.GetInt(SendKey, 0) == 1 && error == null) presentation.SendDraft();
        }

        private void OnCourtroomEvent(CourtroomEvent courtroomEvent)
        {
            // Objections and the player's own counsel are voiced too, each part in its own voice (D-411); so are the verdict,
            // the call of the witness and the court's notices, read by the narrator (D-412).
            if (!Speaks(courtroomEvent)) return;
            Enqueue(courtroomEvent);
        }

        private static bool Speaks(CourtroomEvent courtroomEvent)
        {
            if (!IsVoiced(courtroomEvent.type)) return false;
            // A notice is voiced only when the court's own storyteller or clerk says it (the oath); exhibit details and the
            // hearing's feedback also arrive as notices and stay silent.
            if (courtroomEvent.type == CourtroomEventType.SystemNotice && courtroomEvent.speakerId != CourtroomCharacterIds.Narrator && courtroomEvent.speakerId != CourtroomCharacterIds.Clerk) return false;
            return true;
        }

        public static bool IsVoiced(CourtroomEventType type) => type == CourtroomEventType.CourtStart || type == CourtroomEventType.JudgeSpeak || type == CourtroomEventType.LawyerSpeak
            || type == CourtroomEventType.WitnessSpeak || type == CourtroomEventType.JudgeRuling || type == CourtroomEventType.CourtAdjourned || type == CourtroomEventType.Objection
            || type == CourtroomEventType.StudentSpeak || type == CourtroomEventType.Verdict || type == CourtroomEventType.WitnessCalled || type == CourtroomEventType.SystemNotice;

        /// <summary>Speak a line that is not a courtroom event, such as the prologue's narration or the clerk's call (D-412).</summary>
        public void SpeakLine(string speakerId, string text)
        {
            if (string.IsNullOrWhiteSpace(text)) return;
            Enqueue(new CourtroomEvent(CourtroomEventType.SystemNotice, speakerId, text, CourtroomCameraTarget.WideCourtroom, CourtroomAnimationAction.Speak));
        }

        private void Enqueue(CourtroomEvent courtroomEvent)
        {
            if (tts == null || !isActiveAndEnabled) return;
            npcSpeechQueue.Enqueue(courtroomEvent);
            if (!IsNpcSpeaking) StartCoroutine(SpeakQueued());
        }

        private IEnumerator SpeakQueued()
        {
            IsNpcSpeaking = true; VoiceStateChanged?.Invoke();
            while (isActiveAndEnabled && npcSpeechQueue.Count > 0) yield return Speak(npcSpeechQueue.Dequeue());
            IsNpcSpeaking = false; VoiceStateChanged?.Invoke();
        }

        // One sentence's audio, fetched while the sentence before it plays (D-415).
        // Whole: the clip is the entire line, recorded beforehand; NotRecorded: the service has no recording of it (D-434).
        private sealed class SpeechPiece { public bool Done, Whole, NotRecorded; public AudioClip Clip; public string Error; }

        private IEnumerator FetchPiece(SpeechRequest speech, SpeechPiece piece)
        {
            yield return tts.Speak(speech, value => piece.Clip = value, value => piece.Error = value);
            piece.Done = true;
        }

        private SpeechRequest Request(CourtroomEvent courtroomEvent, VoiceProfile profile, string text, bool whole = false) =>
            new SpeechRequest { characterId = courtroomEvent.speakerId, text = text, voice = profile == null ? courtroomEvent.speakerId : profile.voice, language = config.language, whole = whole };

        private SpeechPiece StartFetch(CourtroomEvent courtroomEvent, VoiceProfile profile, string text)
        {
            var piece = new SpeechPiece();
            StartCoroutine(FetchPiece(Request(courtroomEvent, profile, text), piece));
            return piece;
        }

        // How a line begins (D-434): its recording, whole, when the case file fixes the line; otherwise its first sentence.
        private SpeechPiece StartLine(CourtroomEvent courtroomEvent, VoiceProfile profile, string firstSentence)
        {
            var piece = new SpeechPiece();
            StartCoroutine(FetchStart(Request(courtroomEvent, profile, courtroomEvent.text.Trim(), true), Request(courtroomEvent, profile, firstSentence), piece));
            return piece;
        }

        private IEnumerator FetchStart(SpeechRequest whole, SpeechRequest first, SpeechPiece piece)
        {
            yield return tts.Speak(whole, value => piece.Clip = value, value => piece.Error = value);
            piece.Whole = piece.Clip != null; piece.NotRecorded = !piece.Whole && piece.Error == null;
            if (piece.NotRecorded) yield return FetchPiece(first, piece); else piece.Done = true;
        }

        private static void Discard(SpeechPiece piece) { if (piece?.Clip != null) { Destroy(piece.Clip); piece.Clip = null; } }

        // The next queued line's first sentence, fetched while this line's last sentence plays, so the court does not
        // pause between one speaker and the next (D-415).
        private CourtroomEvent prefetchedEvent, expected; private SpeechPiece prefetchedPiece; private bool lastSentence;
        /// <summary>The line the court will speak after this one. The director hands lines over one at a time, so it says what is
        /// coming, and its first sentence is made while this line's last one plays (D-454).</summary>
        public void Expect(CourtroomEvent next)
        {
            expected = next != null && Speaks(next) ? next : null;
            if (expected != null && lastSentence && IsNpcSpeaking) PrefetchNextLine();
        }
        private static bool SameLine(CourtroomEvent one, CourtroomEvent other) => one != null && other != null && one.speakerId == other.speakerId && one.text == other.text;
        private void PrefetchNextLine()
        {
            if (npcSpeechQueue.Count == 0 && expected == null || prefetchedPiece != null) return;
            var upcoming = npcSpeechQueue.Count > 0 ? npcSpeechQueue.Peek() : expected; expected = null; var first = SpeechChunks.Split(upcoming.text);
            if (first.Count == 0) return;
            var profile = config.characterVoices == null ? null : config.characterVoices.FirstOrDefault(x => x.characterId == upcoming.speakerId);
            prefetchedEvent = upcoming; prefetchedPiece = StartLine(upcoming, profile, first[0]);
        }
        private IEnumerator DropPrefetch()
        {
            var piece = prefetchedPiece; prefetchedPiece = null; prefetchedEvent = null;
            if (piece == null) yield break;
            while (!piece.Done && isActiveAndEnabled) yield return null;
            Discard(piece);
        }

        // A line is spoken a sentence at a time (D-415). Up to SentencesAhead sentences are asked for at once; the service
        // makes them one after another, faster than they are spoken, so a buffer builds while the court speaks and a long
        // sentence after a short one does not leave a silence. A long line starts after its first sentence.
        public const int SentencesAhead = 3;
        private IEnumerator Speak(CourtroomEvent courtroomEvent)
        {
            var profile = config.characterVoices == null ? null : config.characterVoices.FirstOrDefault(x => x.characterId == courtroomEvent.speakerId);
            var sentences = SpeechChunks.Split(courtroomEvent.text);
            if (sentences.Count == 0) yield break;
            lineSkipped = false; lastSentence = false; if (SameLine(expected, courtroomEvent)) expected = null; StartSpeech(courtroomEvent.speakerId); var stopwatch = Stopwatch.StartNew();
            var pieces = new SpeechPiece[sentences.Count]; var asked = 0;
            if (prefetchedPiece != null && SameLine(prefetchedEvent, courtroomEvent)) { pieces[0] = prefetchedPiece; asked = 1; prefetchedPiece = null; prefetchedEvent = null; }
            else if (prefetchedPiece != null) StartCoroutine(DropPrefetch());
            if (asked == 0) { pieces[0] = StartLine(courtroomEvent, profile, sentences[0]); asked = 1; }
            var start = pieces[0]; var total = sentences.Count;
            string error = null; var played = false; var index = 0;
            for (; index < total; index++)
            {
                var current = pieces[index];
                while (true)
                {
                    while (start.NotRecorded && asked < sentences.Count && asked < index + SentencesAhead) { pieces[asked] = StartFetch(courtroomEvent, profile, sentences[asked]); asked++; }
                    if (current.Done || lineSkipped || !isActiveAndEnabled) break;
                    yield return null;
                }
                if (start.Whole) total = 1;
                if (index == 0) { stopwatch.Stop(); TtsMilliseconds = stopwatch.ElapsedMilliseconds; }
                if (!isActiveAndEnabled || lineSkipped) break;   // skipped while it was made: never play it over the next line
                if (!string.IsNullOrWhiteSpace(current.Error) || current.Clip == null) { error = current.Error ?? "empty audio"; break; }
                if (index == total - 1) { lastSentence = true; PrefetchNextLine(); }
                activeSpeechClip = current.Clip; current.Clip = null; CurrentLine = courtroomEvent.text; played = true;
                audioManager.PlayVoice(activeSpeechClip, profile == null ? 1f : profile.pitch);
                while (audioManager.IsVoicePlaying && isActiveAndEnabled) yield return null;
                ReleaseSpeechClip();
                if (index < total - 1 && !lineSkipped) yield return new WaitForSeconds(.12f);   // the breath between sentences
            }
            for (var rest = index; rest < asked; rest++)   // sentences made for a line cut short are freed, never played
            {
                while (!pieces[rest].Done && isActiveAndEnabled) yield return null;
                Discard(pieces[rest]);
            }
            CurrentLine = null;
            if (!isActiveAndEnabled) { ReleaseSpeechClip(); yield break; }
            if (lineSkipped) Diagnostics = "TTS line skipped";
            else if (error != null) { Diagnostics = $"TTS error after {TtsMilliseconds} ms: {error}"; if (!played) presentation.SetVoiceStatus("Court audio could not play. Check the Game view audio icon and Windows output device."); }
            else Diagnostics = start.Whole ? $"TTS {TtsMilliseconds} ms, recorded" : $"TTS {TtsMilliseconds} ms to the first sentence, {sentences.Count} sentence(s)";
            if (interactionStopwatch.IsRunning) { interactionStopwatch.Stop(); TotalVoiceMilliseconds = interactionStopwatch.ElapsedMilliseconds; }
            ReleaseSpeechClip();
            StopSpeech(courtroomEvent.speakerId);
        }

        // The director's skip (D-410): stop the line now playing, or drop it if it is still being synthesised.
        private bool lineSkipped;
        public void SkipCurrentLine() { if (!IsNpcSpeaking) return; lineSkipped = true; audioManager?.StopVoice(); }
        /// <summary>Drop every queued line and stop the one playing (the prologue skipped, D-412).</summary>
        public void ClearQueue() { npcSpeechQueue.Clear(); expected = null; SkipCurrentLine(); if (prefetchedPiece != null && isActiveAndEnabled) StartCoroutine(DropPrefetch()); }
        /// <summary>The text whose audio is playing now, or null between lines (the prologue's card follows it).</summary>
        public string CurrentLine { get; private set; }

        private void ReleaseSpeechClip()
        {
            if (activeSpeechClip == null) return;
            audioManager?.StopVoice();
            Destroy(activeSpeechClip);
            activeSpeechClip = null;
        }

        public void StartSpeech(string characterId) => animations.Play(characterId, CourtroomAnimationAction.Speak);
        public void StopSpeech(string characterId) => animations.Play(characterId, CourtroomAnimationAction.Listen);

        // PCM16 little-endian WAV keeps the provider boundary simple and requires no SDK or client secret.
        private static byte[] ToWav(AudioClip clip, int from, int to)
        {
            var channels = clip.channels; var data = new float[Mathf.Max(1, to - from) * channels]; clip.GetData(data, from); var bytes = new byte[44 + data.Length * 2];
            Array.Copy(System.Text.Encoding.ASCII.GetBytes("RIFF"), 0, bytes, 0, 4); BitConverter.GetBytes(bytes.Length - 8).CopyTo(bytes, 4); Array.Copy(System.Text.Encoding.ASCII.GetBytes("WAVEfmt "), 0, bytes, 8, 8); BitConverter.GetBytes(16).CopyTo(bytes, 16); BitConverter.GetBytes((short)1).CopyTo(bytes, 20); BitConverter.GetBytes((short)channels).CopyTo(bytes, 22); BitConverter.GetBytes(clip.frequency).CopyTo(bytes, 24); BitConverter.GetBytes(clip.frequency * channels * 2).CopyTo(bytes, 28); BitConverter.GetBytes((short)(channels * 2)).CopyTo(bytes, 32); BitConverter.GetBytes((short)16).CopyTo(bytes, 34); Array.Copy(System.Text.Encoding.ASCII.GetBytes("data"), 0, bytes, 36, 4); BitConverter.GetBytes(data.Length * 2).CopyTo(bytes, 40);
            for (var i = 0; i < data.Length; i++) BitConverter.GetBytes((short)Mathf.Clamp(data[i] * short.MaxValue, short.MinValue, short.MaxValue)).CopyTo(bytes, 44 + i * 2); return bytes;
        }
    }
}
