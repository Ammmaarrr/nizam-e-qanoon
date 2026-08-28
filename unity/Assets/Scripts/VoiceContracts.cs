using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;

namespace NizamEQanoon.Unity
{
    [Serializable] public class VoiceConfig { public string sttUrl; public string ttsUrl; public string language; public string sttModel; public string ttsModel; public int timeoutSeconds; public VoiceProfile[] characterVoices; }
    [Serializable] public class VoiceProfile { public string characterId; public string voice; public float rate = 1f; public float pitch = 1f; }
    [Serializable] public class SpeechText { public string text; }
    [Serializable] public class SpeechRequest { public string characterId; public string text; public string voice; public string language; }
    public interface ISpeechToTextService { System.Collections.IEnumerator Transcribe(byte[] wav, Action<string> success, Action<string> failure); }
    public interface ITextToSpeechService { IEnumerator Speak(SpeechRequest request, Action<AudioClip> success, Action<string> failure); }
    public interface ISpeechAnimationController { void StartSpeech(string characterId); void StopSpeech(string characterId); }
    public static class CourtroomVoiceConfig
    {
        public static VoiceConfig Load()
        {
            var asset = UnityEngine.Resources.Load<UnityEngine.TextAsset>("VoiceConfig");
            var config = asset == null ? new VoiceConfig() : UnityEngine.JsonUtility.FromJson<VoiceConfig>(asset.text);
            config.sttUrl = Environment.GetEnvironmentVariable("NQ_UNITY_STT_URL") ?? config.sttUrl;
            config.ttsUrl = Environment.GetEnvironmentVariable("NQ_UNITY_TTS_URL") ?? config.ttsUrl;
            config.language = Environment.GetEnvironmentVariable("NQ_UNITY_STT_LANGUAGE") ?? (config.language ?? "en-PK");
            config.sttModel = Environment.GetEnvironmentVariable("NQ_UNITY_STT_MODEL") ?? config.sttModel;
            config.ttsModel = Environment.GetEnvironmentVariable("NQ_UNITY_TTS_MODEL") ?? config.ttsModel;
            if (config.timeoutSeconds <= 0) config.timeoutSeconds = 20;
            return config;
        }
    }

    // Server endpoints own provider credentials. These adapters deliberately know only the wire contract.
    public sealed class HttpSpeechToTextService : ISpeechToTextService
    {
        private readonly string endpoint; private readonly string model; private readonly int timeoutSeconds;
        public HttpSpeechToTextService(string value, string selectedModel, int timeout) { endpoint = value; model = selectedModel; timeoutSeconds = timeout; }
        public IEnumerator Transcribe(byte[] wav, Action<string> success, Action<string> failure)
        {
            using (var request = new UnityWebRequest(endpoint, UnityWebRequest.kHttpVerbPOST))
            {
                request.uploadHandler = new UploadHandlerRaw(wav); request.downloadHandler = new DownloadHandlerBuffer(); request.SetRequestHeader("Content-Type", "audio/wav"); if (!string.IsNullOrWhiteSpace(model)) request.SetRequestHeader("X-Nizam-Speech-Model", model); request.timeout = timeoutSeconds;
                yield return request.SendWebRequest();
                if (request.result != UnityWebRequest.Result.Success) { failure(request.error); yield break; }
                var response = JsonUtility.FromJson<SpeechText>(request.downloadHandler.text);
                if (response == null || string.IsNullOrWhiteSpace(response.text)) failure("empty transcript"); else success(response.text.Trim());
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
                success(DownloadHandlerAudioClip.GetContent(request));
            }
        }
    }
}
