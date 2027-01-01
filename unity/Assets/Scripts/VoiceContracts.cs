using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;

namespace NizamEQanoon.Unity
{
    // recordingSeconds is the microphone capture window; timeoutSeconds is the per-request STT/TTS
    // HTTP timeout. They never overlap in time: UnityWebRequest's timeout clock starts at
    // SendWebRequest (after EndRecording), so it only bounds upload + server processing + download.
    // One shared setting still coupled them - raising it for network head-room also lengthened every
    // mic buffer, and shrinking the mic window starved the STT/TTS timeout - so they are split here.
    [Serializable] public class VoiceConfig { public string sttUrl; public string ttsUrl; public string language; public string sttModel; public string ttsModel; public int timeoutSeconds; public int recordingSeconds; public VoiceProfile[] characterVoices; }
    [Serializable] public class VoiceProfile { public string characterId; public string voice; public float rate = 1f; public float pitch = 1f; }
    // What was heard (D-431): the words, en or ur, where it was read (gpu | local), and the objection or ruling it calls out.
    [Serializable] public class SpeechText { public string text; public string language; public string engine; public float seconds; public string call; }
    /// <summary>How a recording is to be read. Partial: counsel is still speaking. Ground: the Court has just asked for one.</summary>
    public struct SpeechAsk { public string Language; public bool Partial, Judge, Ground; }
    [Serializable] public class SpeechRequest { public string characterId; public string text; public string voice; public string language; public bool whole; }
    public interface ISpeechToTextService { System.Collections.IEnumerator Transcribe(byte[] wav, SpeechAsk ask, Action<SpeechText> success, Action<string> failure); }
    // Successful synthesis transfers ownership of the generated clip to the caller. A whole line that was never recorded succeeds
    // with no clip: the caller then asks for it a sentence at a time (D-434).
    public interface ITextToSpeechService { IEnumerator Speak(SpeechRequest request, Action<AudioClip> success, Action<string> failure); }
    public interface ISpeechAnimationController { void StartSpeech(string characterId); void StopSpeech(string characterId); }
    public static class CourtroomVoiceConfig
    {
        public static VoiceConfig Load()
        {
            var asset = UnityEngine.Resources.Load<UnityEngine.TextAsset>("VoiceConfig");
            var config = asset == null ? new VoiceConfig() : UnityEngine.JsonUtility.FromJson<VoiceConfig>(asset.text);
            // the voice routes live on the courtroom service, so they follow its address when the launcher gave one (D-421)
            config.sttUrl = Environment.GetEnvironmentVariable("NQ_UNITY_STT_URL") ?? LaunchSettings.Rebase(config.sttUrl);
            config.ttsUrl = Environment.GetEnvironmentVariable("NQ_UNITY_TTS_URL") ?? LaunchSettings.Rebase(config.ttsUrl);
            config.language = Environment.GetEnvironmentVariable("NQ_UNITY_STT_LANGUAGE") ?? (config.language ?? "en-PK");
            config.sttModel = Environment.GetEnvironmentVariable("NQ_UNITY_STT_MODEL") ?? config.sttModel;
            config.ttsModel = Environment.GetEnvironmentVariable("NQ_UNITY_TTS_MODEL") ?? config.ttsModel;
            if (int.TryParse(Environment.GetEnvironmentVariable("NQ_UNITY_RECORDING_SECONDS"), out var recording) && recording > 0) config.recordingSeconds = recording;
            if (int.TryParse(Environment.GetEnvironmentVariable("NQ_UNITY_TIMEOUT_SECONDS"), out var timeout) && timeout > 0) config.timeoutSeconds = timeout;
            if (config.recordingSeconds <= 0) config.recordingSeconds = 15;                 // spoken-submission window; ~480 KB WAV at 16-bit 16 kHz mono
            else if (config.recordingSeconds > 120) config.recordingSeconds = 120;          // stay well under the 10 MB server audio cap
            if (config.timeoutSeconds <= 0) config.timeoutSeconds = 45;                     // cold faster-whisper 'base' load (~6 s) + transcription of a full window (~0.5-2x realtime) + transfer, with margin; warm requests finish in ~1-5 s
            if (config.timeoutSeconds < config.recordingSeconds) config.timeoutSeconds = config.recordingSeconds; // floor only: an HTTP budget below the mic window cannot carry a full-length WAV upload
            return config;
        }
    }

    // Server endpoints own provider credentials. These adapters deliberately know only the wire contract.
    public sealed class HttpSpeechToTextService : ISpeechToTextService
    {
        private readonly string endpoint; private readonly string model; private readonly int timeoutSeconds;
        public HttpSpeechToTextService(string value, string selectedModel, int timeout) { endpoint = value; model = selectedModel; timeoutSeconds = timeout; }
        public IEnumerator Transcribe(byte[] wav, SpeechAsk ask, Action<SpeechText> success, Action<string> failure)
        {
            var address = $"{endpoint}{(endpoint.Contains("?") ? "&" : "?")}language={(string.IsNullOrEmpty(ask.Language) ? "auto" : ask.Language)}{(ask.Partial ? "&partial=true" : "")}{(ask.Judge ? "&judge=true" : "")}{(ask.Ground ? "&ground=true" : "")}";
            using (var request = new UnityWebRequest(address, UnityWebRequest.kHttpVerbPOST))
            {
                request.uploadHandler = new UploadHandlerRaw(wav); request.downloadHandler = new DownloadHandlerBuffer(); request.SetRequestHeader("Content-Type", "audio/wav"); if (!string.IsNullOrWhiteSpace(model)) request.SetRequestHeader("X-Nizam-Speech-Model", model); request.timeout = timeoutSeconds;
                yield return request.SendWebRequest();
                if (request.result != UnityWebRequest.Result.Success) { failure(request.error); yield break; }
                var response = JsonUtility.FromJson<SpeechText>(request.downloadHandler.text);
                if (response == null || string.IsNullOrWhiteSpace(response.text)) failure("empty transcript"); else { response.text = response.text.Trim(); success(response); }
            }
        }
    }

    public sealed class HttpTextToSpeechService : ITextToSpeechService
    {
        private readonly string endpoint; private readonly string model; private readonly int timeoutSeconds;
        public HttpTextToSpeechService(string value, string selectedModel, int timeout) { endpoint = value; model = selectedModel; timeoutSeconds = timeout; }
        public IEnumerator Speak(SpeechRequest speech, Action<AudioClip> success, Action<string> failure)
        {
            using (var request = new UnityWebRequest(endpoint, UnityWebRequest.kHttpVerbPOST))
            {
                request.uploadHandler = new UploadHandlerRaw(System.Text.Encoding.UTF8.GetBytes(JsonUtility.ToJson(speech))); request.downloadHandler = new DownloadHandlerAudioClip(endpoint, AudioType.WAV); request.SetRequestHeader("Content-Type", "application/json"); if (!string.IsNullOrWhiteSpace(model)) request.SetRequestHeader("X-Nizam-Speech-Model", model); request.timeout = timeoutSeconds;
                yield return request.SendWebRequest();
                if (request.result != UnityWebRequest.Result.Success) { failure(request.error); yield break; }
                success(request.responseCode == 204 ? null : DownloadHandlerAudioClip.GetContent(request));
            }
        }
    }
}
