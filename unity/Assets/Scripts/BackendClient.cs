using System;
using System.Collections;
using System.Text;
using UnityEngine;
using UnityEngine.Networking;

namespace NizamEQanoon.Unity
{
    public interface ICourtroomBackend
    {
        string CaseId { get; }
        string UserSide { get; }
        IEnumerator LoadCase(Action<CaseSummary> success, Action<string> failure);
        IEnumerator Respond(RespondRequest body, Action<AgentReply> success, Action<string> failure);
    }

    public interface ITrialBackend
    {
        IEnumerator CreateTrial(Action<TrialState> success, Action<string> failure);
        IEnumerator SubmitTrialAction(string sessionId, TrialAction action, Action<TrialState> success, Action<string> failure);
    }

    public sealed class BackendClient : ICourtroomBackend, ITrialBackend
    {
        private readonly string baseUrl;
        public string CaseId { get; }
        public string UserSide { get; }
        public bool TrialMode { get; }

        public BackendClient()
        {
            var configAsset = Resources.Load<TextAsset>("BackendConfig");
            var config = configAsset == null ? new BackendConfig() : JsonUtility.FromJson<BackendConfig>(configAsset.text);
            baseUrl = (Environment.GetEnvironmentVariable("NQ_UNITY_BACKEND_URL") ?? config.baseUrl).TrimEnd('/');
            CaseId = string.IsNullOrWhiteSpace(config.caseId) ? "ahmed_appeal" : config.caseId;
            UserSide = (Environment.GetEnvironmentVariable("NQ_UNITY_USER_SIDE") ?? config.userSide ?? "appellant").ToLowerInvariant();
            if (UserSide != "appellant" && UserSide != "state") UserSide = "appellant";
            TrialMode = !string.Equals(Environment.GetEnvironmentVariable("NQ_UNITY_MODE") ?? config.mode, "appellate", StringComparison.OrdinalIgnoreCase);
            Debug.Log($"Courtroom API configured for {baseUrl}, case {CaseId}, side {UserSide}, mode {(TrialMode ? "trial" : "appellate")}.");
        }

        public IEnumerator LoadCase(Action<CaseSummary> success, Action<string> failure)
        {
            using (var request = UnityWebRequest.Get($"{baseUrl}/cases/{CaseId}"))
            {
                Debug.Log($"Courtroom API GET {request.url}");
                yield return request.SendWebRequest();
                if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
                try { success(JsonUtility.FromJson<CaseSummary>(request.downloadHandler.text)); }
                catch (Exception exception) { failure($"Invalid case response: {exception.Message}"); }
            }
        }

        public IEnumerator Respond(RespondRequest body, Action<AgentReply> success, Action<string> failure)
        {
            var request = new UnityWebRequest($"{baseUrl}/session/respond", UnityWebRequest.kHttpVerbPOST);
            request.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(JsonUtility.ToJson(body)));
            request.downloadHandler = new DownloadHandlerBuffer();
            request.SetRequestHeader("Content-Type", "application/json");
            Debug.Log($"Courtroom API POST {request.url} ({body.round}, {body.prompt_version})");
            yield return request.SendWebRequest();
            if (request.result != UnityWebRequest.Result.Success)
            {
                failure(ErrorDetail(request));
            }
            else
            {
                try { success(JsonUtility.FromJson<AgentReply>(request.downloadHandler.text)); }
                catch (Exception exception) { failure($"Invalid courtroom response: {exception.Message}"); }
            }
            request.Dispose();
        }

        public IEnumerator CreateTrial(Action<TrialState> success, Action<string> failure)
        {
            yield return SendTrial($"{baseUrl}/sessions", UnityWebRequest.kHttpVerbPOST, "{}", success, failure);
        }

        public IEnumerator SubmitTrialAction(string sessionId, TrialAction action, Action<TrialState> success, Action<string> failure)
        {
            yield return SendTrial($"{baseUrl}/sessions/{sessionId}/actions", UnityWebRequest.kHttpVerbPOST, JsonUtility.ToJson(action), success, failure);
        }

        private IEnumerator SendTrial(string url, string method, string body, Action<TrialState> success, Action<string> failure)
        {
            using (var request = new UnityWebRequest(url, method))
            {
                request.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(body)); request.downloadHandler = new DownloadHandlerBuffer(); request.SetRequestHeader("Content-Type", "application/json");
                yield return request.SendWebRequest();
                if (request.result != UnityWebRequest.Result.Success) { failure(ErrorDetail(request)); yield break; }
                try { success(JsonUtility.FromJson<TrialState>(request.downloadHandler.text)); }
                catch (Exception exception) { failure($"Invalid trial response: {exception.Message}"); }
            }
        }

        private static string ErrorDetail(UnityWebRequest request)
        {
            var body = request.downloadHandler == null ? null : request.downloadHandler.text;
            if (!string.IsNullOrWhiteSpace(body))
            {
                var error = JsonUtility.FromJson<ApiError>(body);
                if (error != null && !string.IsNullOrWhiteSpace(error.detail)) return error.detail;
            }
            return request.error;
        }
    }
}
