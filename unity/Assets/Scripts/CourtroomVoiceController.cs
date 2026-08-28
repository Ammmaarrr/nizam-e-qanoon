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
        private string microphone;
        private readonly Queue<CourtroomEvent> npcSpeechQueue = new Queue<CourtroomEvent>();
        private readonly Stopwatch interactionStopwatch = new Stopwatch();
        public bool IsRecording { get; private set; }
        public bool IsNpcSpeaking { get; private set; }
        public bool IsSpeechRecognitionConfigured => stt != null;
        public string Transcript { get; private set; }
        public long SttMilliseconds { get; private set; }
        public long TtsMilliseconds { get; private set; }
        public long TotalVoiceMilliseconds { get; private set; }
        public bool IsPlayerTurn => (canCaptureText?.Invoke() ?? (simulation != null && simulation.CanSubmit)) && !IsNpcSpeaking;
        public string DevelopmentDiagnostics => $"Mic: {(IsRecording ? "recording" : "idle")} | Turn: {(IsPlayerTurn ? "PLAYER" : "NPC/WAIT")} | Transcript: {(string.IsNullOrWhiteSpace(Transcript) ? "none" : Transcript)}\nSTT: {SttMilliseconds} ms | Backend: {simulation?.LastBackendMilliseconds ?? 0} ms | TTS: {TtsMilliseconds} ms | Total: {TotalVoiceMilliseconds} ms | {Diagnostics}";
        public string Diagnostics { get; private set; } = "Voice: loading configuration";

        public void Initialize(CourtroomSimulation value, CourtroomEventDispatcher eventDispatcher, CourtroomPresentation ui, CourtroomAnimationController animation, CourtroomAudioManager audioManager, Func<bool> trialCanCaptureText = null)
        {
            simulation = value; dispatcher = eventDispatcher; presentation = ui; animations = animation; canCaptureText = trialCanCaptureText; config = CourtroomVoiceConfig.Load();
            this.audioManager = audioManager; stt = string.IsNullOrWhiteSpace(config.sttUrl) ? null : new HttpSpeechToTextService(config.sttUrl, config.sttModel, config.timeoutSeconds); tts = string.IsNullOrWhiteSpace(config.ttsUrl) ? null : new HttpTextToSpeechService(config.ttsUrl, config.ttsModel, config.timeoutSeconds);
            Diagnostics = $"Voice: STT {(string.IsNullOrWhiteSpace(config.sttUrl) ? "off" : "configured")}, TTS {(string.IsNullOrWhiteSpace(config.ttsUrl) ? "off" : "configured")}, {config.language}";
            dispatcher.Dispatched += OnCourtroomEvent;
        }

        private void OnDestroy() { if (dispatcher != null) dispatcher.Dispatched -= OnCourtroomEvent; }

        public event Action VoiceStateChanged;
        public void ToggleRecording() { if (IsRecording) EndRecording(); else BeginRecording(); }

        private void BeginRecording() { StartCoroutine(BeginRecordingWhenPermitted()); }
        private IEnumerator BeginRecordingWhenPermitted()
        {
            yield return null;
            if (!simulation.CanSubmit) { presentation.SetVoiceStatus("Voice input is available when it is your turn."); yield break; }
            if (stt == null) { presentation.SetVoiceStatus("Speech recognition is not configured. Type your submission instead."); yield break; }
#if UNITY_ANDROID || UNITY_IOS || UNITY_WEBGL
            if (!Application.HasUserAuthorization(UserAuthorization.Microphone))
            {
                yield return Application.RequestUserAuthorization(UserAuthorization.Microphone);
                if (!Application.HasUserAuthorization(UserAuthorization.Microphone)) { presentation.SetVoiceStatus("Microphone permission was not granted. You can type your response instead."); yield break; }
            }
#endif
            var devices = Microphone.devices;
            if (devices == null || devices.Length == 0) { presentation.SetVoiceStatus("No microphone was found. Check microphone permission, then try again."); yield break; }
            microphone = devices[0]; recording = Microphone.Start(microphone, false, config.timeoutSeconds, 16000); IsRecording = recording != null;
            interactionStopwatch.Reset(); interactionStopwatch.Start();
            presentation.SetVoiceStatus(IsRecording ? "Recording… tap Stop to transcribe." : "Could not start the microphone. Check permission and try again.");
            VoiceStateChanged?.Invoke();
        }

        private void EndRecording()
        {
            var samples = Microphone.GetPosition(microphone); Microphone.End(microphone); IsRecording = false;
            VoiceStateChanged?.Invoke();
            if (recording == null || samples < 16000) { presentation.SetVoiceStatus("That recording was too short. Hold for at least one second and try again."); return; }
            presentation.SetVoiceStatus("Transcribing your submission…"); StartCoroutine(Transcribe(ToWav(recording, samples)));
        }

        private IEnumerator Transcribe(byte[] wav)
        {
            var stopwatch = Stopwatch.StartNew();
            string transcript = null; string error = null; yield return stt.Transcribe(wav, value => transcript = value, value => error = value); stopwatch.Stop(); SttMilliseconds = stopwatch.ElapsedMilliseconds;
            if (!string.IsNullOrWhiteSpace(error)) { Diagnostics = $"STT error after {SttMilliseconds} ms: {error}"; presentation.SetVoiceStatus("Speech recognition could not reach the service. You can type your response and retry later."); yield break; }
            if (string.IsNullOrWhiteSpace(transcript)) { presentation.SetVoiceStatus("No clear speech was detected. Please try again or type your response."); yield break; }
            Transcript = transcript; Diagnostics = $"STT {SttMilliseconds} ms"; presentation.SetPlayerTranscript(transcript);
        }

        private void OnCourtroomEvent(CourtroomEvent courtroomEvent)
        {
            if (courtroomEvent.type != CourtroomEventType.CourtStart && courtroomEvent.type != CourtroomEventType.JudgeSpeak && courtroomEvent.type != CourtroomEventType.LawyerSpeak && courtroomEvent.type != CourtroomEventType.WitnessSpeak && courtroomEvent.type != CourtroomEventType.JudgeRuling && courtroomEvent.type != CourtroomEventType.CourtAdjourned) return;
            if (tts == null) return;
            npcSpeechQueue.Enqueue(courtroomEvent);
            if (!IsNpcSpeaking) StartCoroutine(SpeakQueued());
        }

        private IEnumerator SpeakQueued()
        {
            IsNpcSpeaking = true; VoiceStateChanged?.Invoke();
            while (npcSpeechQueue.Count > 0) yield return Speak(npcSpeechQueue.Dequeue());
            IsNpcSpeaking = false; VoiceStateChanged?.Invoke();
        }

        private IEnumerator Speak(CourtroomEvent courtroomEvent)
        {
            var profile = config.characterVoices == null ? null : config.characterVoices.FirstOrDefault(x => x.characterId == courtroomEvent.speakerId);
            var speech = new SpeechRequest { characterId = courtroomEvent.speakerId, text = courtroomEvent.text, voice = profile == null ? courtroomEvent.speakerId : profile.voice, language = config.language };
            StartSpeech(courtroomEvent.speakerId); var stopwatch = Stopwatch.StartNew(); AudioClip clip = null; string error = null;
            yield return tts.Speak(speech, value => clip = value, value => error = value); stopwatch.Stop(); TtsMilliseconds = stopwatch.ElapsedMilliseconds;
            if (string.IsNullOrWhiteSpace(error) && clip != null) { audioManager.PlayVoice(clip, profile == null ? 1f : profile.pitch); yield return new WaitForSeconds(clip.length); Diagnostics = $"TTS {TtsMilliseconds} ms"; }
            else Diagnostics = $"TTS error after {TtsMilliseconds} ms: {error ?? "empty audio"}";
            if (interactionStopwatch.IsRunning) { interactionStopwatch.Stop(); TotalVoiceMilliseconds = interactionStopwatch.ElapsedMilliseconds; }
            StopSpeech(courtroomEvent.speakerId);
            IsNpcSpeaking = false; VoiceStateChanged?.Invoke();
        }

        public void StartSpeech(string characterId) => animations.Play(characterId, CourtroomAnimationAction.Speak);
        public void StopSpeech(string characterId) => animations.Play(characterId, CourtroomAnimationAction.Listen);

        // PCM16 little-endian WAV keeps the provider boundary simple and requires no SDK or client secret.
        private static byte[] ToWav(AudioClip clip, int samples)
        {
            var channels = clip.channels; var data = new float[samples * channels]; clip.GetData(data, 0); var bytes = new byte[44 + data.Length * 2];
            Array.Copy(System.Text.Encoding.ASCII.GetBytes("RIFF"), 0, bytes, 0, 4); BitConverter.GetBytes(bytes.Length - 8).CopyTo(bytes, 4); Array.Copy(System.Text.Encoding.ASCII.GetBytes("WAVEfmt "), 0, bytes, 8, 8); BitConverter.GetBytes(16).CopyTo(bytes, 16); BitConverter.GetBytes((short)1).CopyTo(bytes, 20); BitConverter.GetBytes((short)channels).CopyTo(bytes, 22); BitConverter.GetBytes(clip.frequency).CopyTo(bytes, 24); BitConverter.GetBytes(clip.frequency * channels * 2).CopyTo(bytes, 28); BitConverter.GetBytes((short)(channels * 2)).CopyTo(bytes, 32); BitConverter.GetBytes((short)16).CopyTo(bytes, 34); Array.Copy(System.Text.Encoding.ASCII.GetBytes("data"), 0, bytes, 36, 4); BitConverter.GetBytes(data.Length * 2).CopyTo(bytes, 40);
            for (var i = 0; i < data.Length; i++) BitConverter.GetBytes((short)Mathf.Clamp(data[i] * short.MaxValue, short.MinValue, short.MaxValue)).CopyTo(bytes, 44 + i * 2); return bytes;
        }
    }
}
