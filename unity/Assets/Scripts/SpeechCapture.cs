using System;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    /// <summary>Where the player's voice comes from: the machine's microphone, or a recording played in its place (D-431).</summary>
    public interface IMicrophoneSource { AudioClip Open(int seconds); int Position { get; } bool Running { get; } void Close(); }

    public sealed class DeviceMicrophone : IMicrophoneSource
    {
        private readonly string device;
        public DeviceMicrophone(string name) { device = name; }
        public AudioClip Open(int seconds) => Microphone.Start(device, false, seconds, SpeechActivity.Rate);
        public int Position => Microphone.GetPosition(device);
        public bool Running => Microphone.IsRecording(device);
        public void Close() => Microphone.End(device);
    }

    /// <summary>A recording heard at the speed it was spoken, so the whole path can be checked with no one at the desk.</summary>
    public sealed class RecordedMicrophone : IMicrophoneSource
    {
        private readonly float[] samples; private float opened; private int length;
        public RecordedMicrophone(float[] recorded) { samples = recorded; }
        public AudioClip Open(int seconds)
        {
            length = seconds * SpeechActivity.Rate; var clip = AudioClip.Create("Recorded microphone", length, 1, SpeechActivity.Rate, false);
            var data = new float[length]; Array.Copy(samples, data, Mathf.Min(samples.Length, length)); clip.SetData(data, 0);
            opened = Time.realtimeSinceStartup; return clip;
        }
        public int Position => Mathf.Min(length, Mathf.RoundToInt((Time.realtimeSinceStartup - opened) * SpeechActivity.Rate));
        public bool Running => Position < length;
        public void Close() { }
    }

    /// <summary>Tells speech from the room it is spoken in, as the samples arrive: when it began, when it last sounded, and how
    /// loud it is now. The room's own noise is measured all the time, so a fan or a far-off voice does not count as counsel.</summary>
    public sealed class SpeechActivity
    {
        public const int Rate = 16000;
        private const int Frame = 320, Window = 100;          // 20 ms; the quietest part of the last two seconds is the room
        private const float Quietest = .004f, Above = 1.8f;   // speech is this much louder than the room, and never below the first
        private readonly float[] recent = new float[Window]; private readonly float[] sorted = new float[Window];
        private int frames, loudRun, quietRun, carried; private float carriedSum;

        public bool HasSpeech { get; private set; }
        public int FirstSpeech { get; private set; }
        public int LastSpeech { get; private set; }
        public int Heard => frames * Frame;
        public float Silence => HasSpeech ? (Heard - LastSpeech) / (float)Rate : 0f;
        public float Spoken => HasSpeech ? (LastSpeech - FirstSpeech) / (float)Rate : 0f;
        /// <summary>0 to 1, for the level shown on the button.</summary>
        public float Level { get; private set; }

        public void Feed(float[] samples, int count)
        {
            for (var index = 0; index < count; index++)
            {
                carriedSum += samples[index] * samples[index];
                if (++carried < Frame) continue;
                Take(Mathf.Sqrt(carriedSum / Frame)); carried = 0; carriedSum = 0f;
            }
        }

        private void Take(float loudness)
        {
            recent[frames % Window] = loudness; frames++;
            var kept = Mathf.Min(frames, Window); Array.Copy(recent, sorted, kept); Array.Sort(sorted, 0, kept);
            var room = Mathf.Min(sorted[kept / 10], .03f);
            var loud = loudness > Mathf.Max(Quietest, room * Above);
            Level = Mathf.Lerp(Level, Mathf.Clamp01(Mathf.Log10(Mathf.Max(loudness, .001f) / .003f) / 1.7f), .5f);
            loudRun = loud ? loudRun + 1 : 0; quietRun = loud ? 0 : quietRun + 1;
            // A click is one or two frames; a syllable is at least four. Once speaking, two are enough to carry on.
            if (loudRun < (HasSpeech && quietRun == 0 && Heard - LastSpeech < Rate / 2 ? 2 : 4)) return;
            if (!HasSpeech) { HasSpeech = true; FirstSpeech = Mathf.Max(0, (frames - loudRun) * Frame); }
            LastSpeech = frames * Frame;
        }
    }
}
