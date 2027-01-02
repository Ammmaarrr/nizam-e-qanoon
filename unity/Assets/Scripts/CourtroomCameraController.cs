using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomCameraController : MonoBehaviour
    {
        private const float ZoomedOutFieldOfView = 52f;
        private const float ZoomedInFieldOfView = 28f;
        private const float DefaultZoom = .54625f; // Preserves the approved 38.89-degree default view.
        private struct CameraPreset
        {
            public string label; public Vector3 position; public Vector3 lookAt;
            public CameraPreset(string value, Vector3 point, Vector3 target) { label = value; position = point; lookAt = target; }
        }
        private Transform judge;
        private Transform focus;
        public CourtroomCameraTarget CurrentTarget { get; private set; } = CourtroomCameraTarget.WideCourtroom;

        private Transform defence;
        private Transform prosecution;
        private Transform witness;
        private Transform accused;
        private Transform wide;
        private Transform evidence;
        private Transform desiredCamera;
        private Transform judgeFraming;
        private Transform wideFraming;
        private Transform defenceFraming;
        private Transform playerFollow;
        private Transform portraitHead;
        private Renderer[] portraitRenderers;

        public void Initialize(Transform judgeTarget, Transform defenceTarget, Transform prosecutionTarget, Transform witnessTarget)
            => Initialize(judgeTarget, defenceTarget, prosecutionTarget, witnessTarget, witnessTarget, null, null, null, null, null, null);

        public void Initialize(Transform judgeTarget, Transform defenceTarget, Transform prosecutionTarget, Transform witnessTarget, Transform accusedTarget,
            Transform judgeCamera, Transform defenceCamera, Transform prosecutionCamera, Transform witnessCamera, Transform accusedCamera, Transform wideCamera)
        {
            judge = judgeTarget; defence = defenceTarget; prosecution = prosecutionTarget; witness = witnessTarget;
            accused = accusedTarget; wide = wideCamera; evidence = judgeCamera;
            judgeView = judgeCamera; defenceView = defenceCamera; prosecutionView = prosecutionCamera; witnessView = witnessCamera; accusedView = accusedCamera;
        }
        /// <summary>The witness now in the box (D-429): the shots of the box follow whoever takes it.</summary>
        public void SetWitness(Transform value) { if (value == null || value == witness) return; if (subjectActor == witness) subjectActor = value; witness = value; if (CurrentTarget == CourtroomCameraTarget.Witness) Focus(CurrentTarget); }
        public void SetEvidenceTarget(Transform target) => evidence = target;
        public void SetFramingTargets(Transform judgeTarget, Transform wideTarget, Transform defenceTarget = null) { judgeFraming = judgeTarget; wideFraming = wideTarget; defenceFraming = defenceTarget; }
        private Transform judgeView;
        private Transform defenceView;
        private Transform prosecutionView;
        private Transform witnessView;
        private Transform accusedView;
        private CameraPreset[] presets;
        private int presetIndex;
        private bool hasPreset;
        public string CurrentViewLabel { get; private set; } = "Camera";
        public float Zoom { get; private set; } = DefaultZoom;

        public void SetZoom(float value)
        {
            Zoom = Mathf.Clamp01(value);
            if (Camera.main != null) Camera.main.fieldOfView = Mathf.Lerp(ZoomedOutFieldOfView, ZoomedInFieldOfView, Zoom);
        }

        // Profiling aid: when hard-locked the camera is pinned to one fixed pose every frame and every
        // external cut request (Focus/SnapFocus/CycleView) is ignored, so frame-time samples are comparable.
        private bool hardLocked;
        private Vector3 lockPosition;
        private Vector3 lockLookAt;
        // Judge J1 (bench) view, shared with the opening sequence's last shot. The probe file can override it for tuning.
        public static Vector3 JudgeBenchPosition => CourtroomRenderProbe.TryVector("j1pos", out var v) ? v : new Vector3(0f, 2.5f, 2.75f);
        public static Vector3 JudgeBenchLook => CourtroomRenderProbe.TryVector("j1look", out var v) ? v : new Vector3(0f, 2.8f, 5.95f);
        public bool IsHardLocked => hardLocked;
        public void HardLock(Vector3 position, Vector3 lookAt) { hardLocked = true; lockPosition = position; lockLookAt = lookAt; }
        public void ClearHardLock() => hardLocked = false;

        // ---- the player's own eyes (D-429) ------------------------------------------------------------------------------
        // Director: the court is cut as a film is. Third person: over the player's shoulder. First person: from their own eyes.
        // In the last two the camera never cuts; it turns to whoever speaks, and the right mouse button looks around.
        public enum ViewMode { Director, ThirdPerson, FirstPerson }
        public const string ViewKey = "NizamEQanoon.View";
        public ViewMode Mode { get; private set; } = ViewMode.Director;
        public string ModeLabel => Mode == ViewMode.FirstPerson ? "First person" : Mode == ViewMode.ThirdPerson ? "Third person" : "Director";
        private Transform player, playerHead; private Renderer[] playerBody; private float eyeHeight;
        private Vector3 subject; private bool hasSubject; private Vector2 glance; private Vector3 eye; private bool eyePlaced;

        /// <summary>Whose eyes the first and third person views use: the player's own part in this hearing.</summary>
        public void SetPlayer(Transform value)
        {
            ShowPlayer(true);
            player = value; playerHead = null; eyePlaced = false; playerBody = player == null ? System.Array.Empty<Renderer>() : player.GetComponentsInChildren<Renderer>();
            var animator = player == null ? null : player.GetComponentInChildren<Animator>();
            if (animator != null && animator.isHuman) playerHead = animator.GetBoneTransform(HumanBodyBones.Head);
            SetMode((ViewMode)Mathf.Clamp(PlayerPrefs.GetInt(ViewKey, 0), 0, 2));
        }
        public void NextMode() { SetMode((ViewMode)(((int)Mode + 1) % 3)); PlayerPrefs.SetInt(ViewKey, (int)Mode); PlayerPrefs.Save(); }
        public void SetMode(ViewMode value) { ShowPlayer(true); Mode = player == null ? ViewMode.Director : value; eyePlaced = false; glance = Vector2.zero; if (Mode == ViewMode.Director) SnapFocus(CurrentTarget); ShowPlayer(Mode != ViewMode.FirstPerson); }
        // In the first person the player's body still casts its shadow and is not drawn, so no one looks out through their own face.
        private void ShowPlayer(bool visible) { foreach (var part in playerBody ?? System.Array.Empty<Renderer>()) if (part != null) part.shadowCastingMode = visible ? UnityEngine.Rendering.ShadowCastingMode.On : UnityEngine.Rendering.ShadowCastingMode.ShadowsOnly; }

        private static Vector3 HeadOf(Transform actor)
        {
            var animator = actor.GetComponentInChildren<Animator>();
            var head = animator != null && animator.isHuman ? animator.GetBoneTransform(HumanBodyBones.Head) : null;
            return head != null ? head.position + Vector3.up * .06f : actor.position + Vector3.up * 1.55f;
        }
        private Transform ActorFor(CourtroomCameraTarget target) => target == CourtroomCameraTarget.Defence ? defence : target == CourtroomCameraTarget.Prosecution ? prosecution : target == CourtroomCameraTarget.Witness ? witness
            : target == CourtroomCameraTarget.Accused ? accused : target == CourtroomCameraTarget.Judge ? judge : null;
        private void Attend(CourtroomCameraTarget target)
        {
            var actor = ActorFor(target);
            if (actor != null && actor != player) { subjectActor = actor; hasSubject = true; }  // when the player speaks, they go on looking at whom they address
        }
        private Transform subjectActor;

        private void Embody(Transform view)
        {
            var head = playerHead != null ? playerHead.position : player.position + Vector3.up * 1.55f;
            eye = eyePlaced ? Vector3.Lerp(eye, head, 1f - Mathf.Exp(-Time.deltaTime * 9f)) : head; // the walk and the breath, without the jitter of the bone
            var target = hasSubject && subjectActor != null ? HeadOf(subjectActor) : new Vector3(0f, 2.4f, 5.5f);
            subject = eyePlaced ? Vector3.Lerp(subject, target, 1f - Mathf.Exp(-Time.deltaTime * 4.5f)) : target;
            var typing = UnityEngine.EventSystems.EventSystem.current != null && UnityEngine.EventSystems.EventSystem.current.IsPointerOverGameObject();
            if (Application.isFocused && Input.GetMouseButton(1) && !typing) { glance.x = Mathf.Clamp(glance.x + Input.GetAxis("Mouse X") * 2.4f, -120f, 120f); glance.y = Mathf.Clamp(glance.y - Input.GetAxis("Mouse Y") * 2.0f, -35f, 35f); }
            else if (CourtroomTouch.Looking) { var look = CourtroomTouch.Look; glance.x = Mathf.Clamp(glance.x - look.x * 110f, -120f, 120f); glance.y = Mathf.Clamp(glance.y + look.y * 70f, -35f, 35f); } // the court follows the finger
            else if (!Input.GetMouseButton(1)) glance = Vector2.MoveTowards(glance, Vector2.zero, Time.deltaTime * 45f);
            var gaze = subject - eye; if (gaze.sqrMagnitude < .01f) gaze = Vector3.forward;
            var turn = Quaternion.LookRotation(gaze); var flat = Quaternion.Euler(0f, turn.eulerAngles.y + glance.x, 0f);
            if (Mode == ViewMode.FirstPerson)
            {
                view.position = eye + flat * new Vector3(0f, .07f, .10f);
                view.rotation = flat * Quaternion.Euler(Mathf.DeltaAngle(0f, turn.eulerAngles.x) + glance.y + 3.5f, 0f, 0f); // a little down, so faces sit above the dialogue
            }
            else
            {
                if (player == judge) { AlongTheBench(view); eyePlaced = true; return; }
                var behind = new Vector3(.62f, .34f, -1.75f);
                var place = eye + flat * behind; place.x = Mathf.Clamp(place.x, -6.4f, 6.4f); place.y = Mathf.Clamp(place.y, .8f, 5f); place.z = Mathf.Clamp(place.z, -11f, 6.75f);
                view.position = place;
                var look = Vector3.Lerp(eye + flat * new Vector3(0f, 0f, 3f), subject, Mathf.Abs(glance.x) < 1f ? 1f : 0f);
                view.rotation = Quaternion.LookRotation(look - place) * Quaternion.Euler(glance.y + 4f, 0f, 0f);
            }
            eyePlaced = true;
        }

        // The bench stands against its panelling, so there is no shoulder to look over: the Judge is seen in profile from the far end
        // of the bench, with whoever speaks beyond them (D-430). The camera changes ends only when the speaker is plainly on the other side.
        private float benchEnd = -1f;
        private void AlongTheBench(Transform view)
        {
            if (subject.x < -.8f) benchEnd = 1f; else if (subject.x > .3f || !eyePlaced) benchEnd = -1f;
            var place = new Vector3(eye.x + benchEnd * 3.1f, eye.y + .28f, eye.z - .35f); view.position = place;
            var toJudge = eye - place; var toSubject = subject - place;
            var near = Mathf.Atan2(toJudge.x, toJudge.z) * Mathf.Rad2Deg; var far = near + Mathf.DeltaAngle(near, Mathf.Atan2(toSubject.x, toSubject.z) * Mathf.Rad2Deg);
            var aim = Mathf.MoveTowards(near, far, Mathf.Max(Mathf.Min(Mathf.Abs(far - near) * .38f, 17f), Mathf.Abs(far - near) - 32f)); // clear of the notes, and the speaker never out of frame
            view.rotation = Quaternion.Euler(9f + glance.y, aim + glance.x, 0f);
        }

        private void LateUpdate()
        {
            if (Camera.main == null) return;
            if (Mode != ViewMode.Director && player != null && !hardLocked)
            {
                Camera.main.fieldOfView = (Mode == ViewMode.FirstPerson ? Mathf.Lerp(72f, 40f, Zoom) : Mathf.Lerp(player == judge ? 54f : 64f, 34f, Zoom)) - punch * .4f; punch = Mathf.MoveTowards(punch, 0f, Time.deltaTime * 9f);
                Embody(Camera.main.transform);
                return;
            }
            Camera.main.fieldOfView = Mathf.Lerp(ZoomedOutFieldOfView, ZoomedInFieldOfView, Zoom) - punch;
            punch = Mathf.MoveTowards(punch, 0f, Time.deltaTime * 9f);
            if (hardLocked)
            {
                var locked = Camera.main.transform;
                locked.position = lockPosition;
                locked.rotation = Quaternion.LookRotation(lockLookAt - lockPosition);
                return;
            }
            if (playerFollow != null)
            {
                var position = playerFollow.position + new Vector3(0, 2.1f, -4.2f);
                Camera.main.transform.position = Vector3.Lerp(Camera.main.transform.position, position, Time.deltaTime * 6f);
                Camera.main.transform.rotation = Quaternion.Slerp(Camera.main.transform.rotation, Quaternion.LookRotation(playerFollow.position + Vector3.up * 1.25f - Camera.main.transform.position), Time.deltaTime * 7f);
                return;
            }
            if (hasPreset)
            {
                Camera.main.transform.position = Vector3.Lerp(Camera.main.transform.position, presets[presetIndex].position, Time.deltaTime * (Time.time < driftUntil ? .55f : 3f));
                Camera.main.transform.rotation = Quaternion.Slerp(Camera.main.transform.rotation, Quaternion.LookRotation(PresetLookAt() - Camera.main.transform.position), Time.deltaTime * 4f);
                return;
            }
            if (desiredCamera != null) Camera.main.transform.position = Vector3.Lerp(Camera.main.transform.position, desiredCamera.position, Time.deltaTime * 3f);
            if (focus != null) Camera.main.transform.rotation = Quaternion.Slerp(Camera.main.transform.rotation, Quaternion.LookRotation(focus.position - Camera.main.transform.position), Time.deltaTime * 4f);
        }

        /// <summary>Where the lens is focused (D-430): the person the shot is of, or nothing in a view of the whole court.</summary>
        public bool FocusPoint(out Vector3 point)
        {
            point = Vector3.zero; if (hardLocked || playerFollow != null) return false;
            if (Mode != ViewMode.Director && player != null) { point = subject; return eyePlaced && hasSubject; }
            if (!hasPreset || presetIndex != 0 || portraitHead == null && CurrentTarget != CourtroomCameraTarget.Evidence && (portraitRenderers == null || portraitRenderers.Length == 0)) return false;
            point = portraitHead != null ? portraitHead.position : PresetLookAt(); return true;
        }

        public void Focus(CourtroomCameraTarget target)
        {
            Attend(target);
            if (hardLocked) return;
            CurrentTarget = target;
            presets = PresetsFor(target); presetIndex = 0; hasPreset = presets.Length > 0; CurrentViewLabel = hasPreset ? presets[0].label : "Camera";
            focus = target == CourtroomCameraTarget.Defence ? defenceFraming ?? defence
                : target == CourtroomCameraTarget.Prosecution ? prosecution
                : target == CourtroomCameraTarget.Witness ? witness
                : target == CourtroomCameraTarget.Accused ? accused
                : target == CourtroomCameraTarget.Evidence ? evidence
                : target == CourtroomCameraTarget.WideCourtroom ? wideFraming ?? judge
                : judgeFraming ?? judge;
            desiredCamera = target == CourtroomCameraTarget.Defence ? defenceView : target == CourtroomCameraTarget.Prosecution ? prosecutionView
                : target == CourtroomCameraTarget.Witness ? witnessView : target == CourtroomCameraTarget.Accused ? accusedView
                : target == CourtroomCameraTarget.Evidence ? judgeView : target == CourtroomCameraTarget.Judge ? judgeView : wide;
            var actor = target == CourtroomCameraTarget.Defence ? defence : target == CourtroomCameraTarget.Prosecution ? prosecution : target == CourtroomCameraTarget.Witness ? witness : target == CourtroomCameraTarget.Accused ? accused : judge;
            portraitHead = null; portraitRenderers = null;
            if (actor != null && target != CourtroomCameraTarget.WideCourtroom && target != CourtroomCameraTarget.Evidence)
            {
                var animator = actor.GetComponentInChildren<Animator>();
                if (animator != null && animator.isHuman) portraitHead = animator.GetBoneTransform(HumanBodyBones.Head);
                if (portraitHead == null) portraitRenderers = actor.GetComponentsInChildren<Renderer>();
            }
            foreach (var ik in FindObjectsByType<CourtroomFootIk>(FindObjectsInactive.Exclude, FindObjectsSortMode.None)) ik.IsFocused = actor != null && ik.transform == actor;
        }

        public void CycleView()
        {
            if (hardLocked || Mode != ViewMode.Director) return;
            EndPlayerFollow();
            if (presets == null || presets.Length == 0) Focus(CurrentTarget);
            else
            {
                presetIndex = (presetIndex + 1) % presets.Length;
                var label = presets[presetIndex].label; // counsel may have moved to the rostrum since the focus (D-414)
                if (label == "Defence D1 - Counsel") presets[presetIndex] = CounselShot(true);
                else if (label == "Prosecution P1 - Counsel") presets[presetIndex] = CounselShot(false);
                CurrentViewLabel = presets[presetIndex].label;
            }
        }

        private static CameraPreset[] WithUniversal(params CameraPreset[] speakerViews)
        {
            var all = new CameraPreset[speakerViews.Length + 2]; speakerViews.CopyTo(all, 0);
            all[all.Length - 2] = new CameraPreset("Full Court - Centre", new Vector3(0, 3.5f, -9.2f), new Vector3(0, 1.95f, 3.5f)); // establishing view: bench, counsel and witness fill the frame
            all[all.Length - 1] = new CameraPreset("Full Court - Side", new Vector3(6.15f, 3.25f, -8.4f), new Vector3(0, 2.5f, 3.2f));
            return all;
        }

        // How far above screen centre the face sits, as a share of half the frame height. The judge's bench view
        // sits higher so the portrait behind the bench falls out of frame (it used to show its bottom edge under the top bar).
        // In the hearing the tutorial panel (lower edge about y 165 of 720) and the dialogue panel (upper edge about y 490) bound the
        // picture, so the judge's whole head has to sit between them: lower than the opening's last shot (D-438 round 3).
        private float FaceHeightOffset => CurrentTarget == CourtroomCameraTarget.Judge ? JudgeHearingFaceHeightOffset : CounselFaceHeightOffset;
        public static float JudgeFaceHeightOffset => CourtroomRenderProbe.TryNumber("j1offset", out var n) ? n : .46f; // the opening's last shot
        public static float JudgeHearingFaceHeightOffset => CourtroomRenderProbe.TryNumber("j1hearing", out var n) ? n : .33f;
        public static float CounselFaceHeightOffset => CourtroomRenderProbe.TryNumber("counseloffset", out var n) ? n : .20f;

        // Where a camera at cameraPosition must look so that the head sits `offset` (share of half the frame height) above centre.
        // The hearing view and the opening sequence's last shot both use it, so the opening ends exactly where the hearing view starts.
        public static Vector3 FaceFramingLook(Vector3 cameraPosition, Vector3 head, float fieldOfView, float offset)
            => head - Vector3.up * (Vector3.Distance(cameraPosition, head) * Mathf.Tan(fieldOfView * Mathf.Deg2Rad * .5f) * offset);

        private Vector3 PresetLookAt()
        {
            var authored = presets[presetIndex].lookAt;
            if (presetIndex != 0) return authored; // Preserve authored establishing and alternate views.
            Vector3 head;
            if (portraitHead != null) head = portraitHead.position;
            else
            {
                Bounds? bounds = null;
                foreach (var renderer in portraitRenderers ?? System.Array.Empty<Renderer>())
                {
                    if (renderer == null || !renderer.enabled || !renderer.gameObject.activeInHierarchy) continue;
                    if (bounds == null) bounds = renderer.bounds;
                    else { var combined = bounds.Value; combined.Encapsulate(renderer.bounds); bounds = combined; }
                }
                if (bounds == null) return authored;
                var body = bounds.Value;
                head = new Vector3(body.center.x, body.max.y - body.size.y * .08f, body.center.z);
            }
            // Place the face above centre, leaving the bottom of the shot for dialogue and input.
            return FaceFramingLook(Camera.main.transform.position, head, Camera.main.fieldOfView, FaceHeightOffset);
        }

        /// <summary>Counsel's close-up from where counsel now stands (D-414): across the well and a little in front, so the
        /// wall, not the open rear, is behind. At counsel's table this is the authored shot; at the rostrum it follows.</summary>
        private CameraPreset CounselShot(bool defenceSide)
        {
            var actor = defenceSide ? defence : prosecution;
            var spot = actor == null ? new Vector3(defenceSide ? -2.55f : 2.55f, 0f, .65f) : new Vector3(actor.position.x, 0f, actor.position.z);
            var eye = defenceSide ? 1.68f : 1.8f; var face = defenceSide ? 1.45f : 1.58f;
            return new CameraPreset(defenceSide ? "Defence D1 - Counsel" : "Prosecution P1 - Counsel",
                spot + new Vector3(defenceSide ? 1.55f : -1.55f, eye, .95f), spot + new Vector3(0f, face, -.05f));
        }

        private CameraPreset[] PresetsFor(CourtroomCameraTarget target)
        {
            if (target == CourtroomCameraTarget.Judge) return WithUniversal(
                new CameraPreset("Judge J1 - Bench", JudgeBenchPosition, JudgeBenchLook),
                new CameraPreset("Judge J2 - From Counsel", new Vector3(0, 2.85f, -5.2f), new Vector3(0, 2.35f, 3.5f)));
            if (target == CourtroomCameraTarget.Defence) return WithUniversal(
                CounselShot(true), // across the well: the left wall, not the open rear, is behind
                new CameraPreset("Defence D2 - Wide", new Vector3(-2.8f, 3.6f, -11f), new Vector3(-2.2f, 1.8f, 2.0f)));
            if (target == CourtroomCameraTarget.Prosecution) return WithUniversal(
                CounselShot(false),
                new CameraPreset("Prosecution P2 - Wide", new Vector3(2.8f, 3.6f, -10.5f), new Vector3(2.2f, 1.8f, 2.0f)));
            if (target == CourtroomCameraTarget.Witness) return WithUniversal(
                new CameraPreset("Witness W1 - Box", new Vector3(.9f, 2.15f, 3.1f), new Vector3(3.7f, 1.95f, 1.5f)),
                new CameraPreset("Witness W2 - Courtroom", new Vector3(-2.8f, 3.6f, -11f), new Vector3(2.8f, 1.8f, 1.9f)));
            if (target == CourtroomCameraTarget.Accused) return WithUniversal(
                new CameraPreset("Accused A1 - Defence Side", new Vector3(-5.9f, 2.9f, .3f), new Vector3(-3.5f, 1.15f, -2.2f))); // pitched down so the open rear of the room stays out of frame
            return WithUniversal();
        }

        // The director (D-410) cuts rather than pans: a hard cut to the speaker, then a slow push-in while they speak.
        private float punch;
        private float driftUntil;
        private const float DriftDistance = .32f;
        public void Punch(float degrees) => punch = Mathf.Max(punch, degrees);
        public void Frame(string label, Vector3 position, Vector3 lookAt, bool drift)
        {
            if (hardLocked || Mode != ViewMode.Director) return;
            EndPlayerFollow();
            presets = WithUniversal(new CameraPreset(label, position, lookAt)); presetIndex = 0; hasPreset = true; CurrentViewLabel = label;
            portraitHead = null; portraitRenderers = null;
            Place(drift);
        }
        public void SnapFocus(CourtroomCameraTarget target) => SnapFocus(target, false);
        public void SnapFocus(CourtroomCameraTarget target, bool drift)
        {
            if (hardLocked) return;
            EndPlayerFollow();
            Focus(target);
            if (Camera.main == null || Mode != ViewMode.Director) return;
            if (hasPreset) { Place(drift); return; }
            if (desiredCamera != null) Camera.main.transform.position = desiredCamera.position;
            if (focus != null) Camera.main.transform.rotation = Quaternion.LookRotation(focus.position - Camera.main.transform.position);
        }
        private void Place(bool drift)
        {
            if (Camera.main == null) return;
            var shot = presets[presetIndex].position; Camera.main.transform.position = shot;
            var look = PresetLookAt();
            if (drift) { Camera.main.transform.position = shot - (look - shot).normalized * DriftDistance; driftUntil = Time.time + 5f; } else driftUntil = 0f;
            Camera.main.transform.LookAt(look);
        }
        public void BeginPlayerFollow(Transform target) { if (!hardLocked) playerFollow = target; }
        public void EndPlayerFollow() { playerFollow = null; }
    }
}
