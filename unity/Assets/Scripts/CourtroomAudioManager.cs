using UnityEngine;

namespace NizamEQanoon.Unity
{
    // One owner for mix levels; new ambience/music/SFX can use these channels without changing voice code.
    public sealed class CourtroomAudioManager : MonoBehaviour
    {
        private AudioSource voice; private AudioSource music; private AudioSource sfx; private AudioSource ambient;
        public float VoiceVolume { get => voice.volume; set => voice.volume = Mathf.Clamp01(value); }
        public float MusicVolume { get => music.volume; set => music.volume = Mathf.Clamp01(value); }
        public float SfxVolume { get => sfx.volume; set => sfx.volume = Mathf.Clamp01(value); }
        public float AmbientVolume { get => ambient.volume; set => ambient.volume = Mathf.Clamp01(value); }

        public void Initialize()
        {
            voice = CreateChannel("Voice"); music = CreateChannel("Music"); sfx = CreateChannel("SFX"); ambient = CreateChannel("Ambient");
        }
        public void PlayVoice(AudioClip clip, float pitch)
        {
            if (clip == null) return; voice.pitch = Mathf.Clamp(pitch, .5f, 2f); voice.PlayOneShot(clip);
        }
        public void StopVoice() { voice.Stop(); }
        private AudioSource CreateChannel(string name) { var source = new GameObject("Audio " + name).AddComponent<AudioSource>(); source.transform.SetParent(transform, false); return source; }
    }
}
