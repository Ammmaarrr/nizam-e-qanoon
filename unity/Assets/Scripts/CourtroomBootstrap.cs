using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomBootstrap : MonoBehaviour
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void EnsureBootstrap()
        {
            if (FindFirstObjectByType<CourtroomBootstrap>() == null)
                new GameObject("Courtroom Prototype").AddComponent<CourtroomBootstrap>();
        }

        private void Start()
        {
            var camera = Camera.main ?? new GameObject("Main Camera", typeof(Camera)).GetComponent<Camera>(); camera.tag = "MainCamera"; camera.transform.SetPositionAndRotation(new Vector3(0, 7, -14), Quaternion.Euler(18, 0, 0));
            if (FindFirstObjectByType<Light>() == null) { var light = new GameObject("Courtroom Light", typeof(Light)).GetComponent<Light>(); light.type = LightType.Directional; light.transform.rotation = Quaternion.Euler(50, -30, 0); }
            var positions = gameObject.AddComponent<CourtroomPositions>();
            positions.Create(CourtroomPositionId.JudgeSeat, new Vector3(0, 3, 5));
            positions.Create(CourtroomPositionId.DefenceSeat, new Vector3(-3, 1.25f, .8f));
            positions.Create(CourtroomPositionId.ProsecutorSeat, new Vector3(3, 1.25f, .8f));
            positions.Create(CourtroomPositionId.WitnessSeat, new Vector3(-5, 1.25f, 3));
            positions.Create(CourtroomPositionId.WitnessStand, new Vector3(-2.2f, 1.25f, 3.8f));
            positions.Create(CourtroomPositionId.AccusedSeat, new Vector3(5, 1.25f, 3));
            positions.Create(CourtroomPositionId.ClerkSeat, new Vector3(0, 1.25f, 3.8f));
            positions.Create(CourtroomPositionId.DefenceStanding, new Vector3(-2.2f, 1.25f, 2));
            positions.Create(CourtroomPositionId.ProsecutorStanding, new Vector3(2.2f, 1.25f, 2));
            positions.Create(CourtroomPositionId.AccusedStanding, new Vector3(5, 1.25f, 2.2f));
            positions.Create(CourtroomPositionId.CourtEntrance, new Vector3(0, 0, -5.5f));
            positions.Create(CourtroomPositionId.EvidencePresentation, new Vector3(0, 1.25f, 3));
            CreateEnvironment();
            var judge = CreateJudge(positions);
            var prosecutor = CreatePerson("Prosecutor - State Counsel", CourtroomCharacterIds.Prosecution, CourtroomCharacterRole.Prosecutor, positions, CourtroomPositionId.ProsecutorSeat, new Color(.5f, .08f, .08f));
            var defence = CreatePerson("Defence Lawyer - Student Counsel", CourtroomCharacterIds.Defence, CourtroomCharacterRole.DefenceLawyer, positions, CourtroomPositionId.DefenceSeat, new Color(.1f, .17f, .35f));
            var witness = CreatePerson("Witness", CourtroomCharacterIds.Witness, CourtroomCharacterRole.Witness, positions, CourtroomPositionId.WitnessSeat, new Color(.3f, .3f, .3f));
            var accused = CreatePerson("Accused", CourtroomCharacterIds.Accused, CourtroomCharacterRole.Accused, positions, CourtroomPositionId.AccusedSeat, new Color(.25f, .25f, .25f));
            var judgeView = CreateAnchor("Camera Judge", new Vector3(0, 4.5f, 1.5f));
            var defenceView = CreateAnchor("Camera Defence", new Vector3(-6, 3, -1));
            var prosecutionView = CreateAnchor("Camera Prosecution", new Vector3(6, 3, -1));
            var witnessView = CreateAnchor("Camera Witness", new Vector3(-5, 3.2f, 0));
            var accusedView = CreateAnchor("Camera Accused", new Vector3(5, 3.2f, 0));
            var wideView = CreateAnchor("Camera Wide Courtroom", new Vector3(0, 7, -14));
            var backend = new BackendClient();
            var simulation = new CourtroomSimulation(backend);
            var presentation = gameObject.AddComponent<CourtroomPresentation>(); presentation.Initialize(simulation);
            var animations = gameObject.AddComponent<CourtroomAnimationController>(); animations.Initialize(FindObjectsByType<CourtroomCharacterController>(FindObjectsSortMode.None));
            var cameraController = gameObject.AddComponent<CourtroomCameraController>(); cameraController.Initialize(judge, defence, prosecutor, witness, accused, judgeView, defenceView, prosecutionView, witnessView, accusedView, wideView);
            cameraController.SetEvidenceTarget(positions.Get(CourtroomPositionId.EvidencePresentation));
            var dispatcher = gameObject.AddComponent<CourtroomEventDispatcher>(); dispatcher.Initialize(simulation, animations, cameraController, presentation);
            var audio = gameObject.AddComponent<CourtroomAudioManager>(); audio.Initialize(); presentation.ConfigureAudio(audio);
            var trial = backend.TrialMode ? gameObject.AddComponent<CourtroomTrialController>() : null;
            if (trial != null) trial.Initialize(backend, dispatcher, presentation);
            var voice = gameObject.AddComponent<CourtroomVoiceController>(); voice.Initialize(simulation, dispatcher, presentation, animations, audio, trial == null ? null : () => trial.CanCaptureText); presentation.ConfigureVoice(voice);
            gameObject.AddComponent<EvidencePresentationController>().Initialize(simulation, dispatcher, positions);
            gameObject.AddComponent<CourtroomDeveloperPanel>().Initialize(dispatcher, voice);
            if (!backend.TrialMode) StartCoroutine(simulation.LoadCase());
        }

        private static Transform CreatePerson(string name, string id, CourtroomCharacterRole role, CourtroomPositions positions, CourtroomPositionId start, Color color)
        {
            var assetRole = role == CourtroomCharacterRole.DefenceLawyer ? "DefenceLawyer" : role == CourtroomCharacterRole.Prosecutor ? "Prosecutor" : role == CourtroomCharacterRole.Witness ? "Witness" : role == CourtroomCharacterRole.Accused ? "Accused" : null;
            var prefab = assetRole == null ? null : Resources.Load<GameObject>("Prefabs/Characters/" + assetRole + "Prefab");
            var person = prefab == null ? GameObject.CreatePrimitive(PrimitiveType.Capsule) : Instantiate(prefab);
            person.name = name; if (prefab == null) { person.transform.localScale = new Vector3(1, 2, 1); person.GetComponent<Renderer>().material.color = color; }
            (person.GetComponent<CourtroomCharacterController>() ?? person.AddComponent<CourtroomCharacterController>()).Initialize(id, role, positions, start); return person.transform;
        }

        private static Transform CreateJudge(CourtroomPositions positions)
        {
            var prefab = Resources.Load<GameObject>("Prefabs/Characters/JudgePrefab");
            if (prefab == null) return CreatePerson("Judge", CourtroomCharacterIds.Judge, CourtroomCharacterRole.Judge, positions, CourtroomPositionId.JudgeSeat, Color.black);
            var judge = Instantiate(prefab); judge.name = "Judge";
            var controller = judge.GetComponent<CourtroomCharacterController>() ?? judge.AddComponent<CourtroomCharacterController>();
            controller.Initialize(CourtroomCharacterIds.Judge, CourtroomCharacterRole.Judge, positions, CourtroomPositionId.JudgeSeat);
            return judge.transform;
        }

        private void CreateEnvironment()
        {
            CreateCube("Courtroom Floor", new Vector3(0, -.5f, 1), new Vector3(18, 1, 18), new Color(.22f, .13f, .08f));
            CreateCube("Judge Bench", new Vector3(0, 1.3f, 5.5f), new Vector3(7, 2.2f, 1), new Color(.3f, .16f, .08f));
            CreateCube("Defence Table", new Vector3(-3, .5f, .8f), new Vector3(3, 1, 1.2f), new Color(.38f, .22f, .1f));
            CreateCube("Prosecution Table", new Vector3(3, .5f, .8f), new Vector3(3, 1, 1.2f), new Color(.38f, .22f, .1f));
            CreateCube("Witness Stand", new Vector3(-2.2f, .65f, 3.8f), new Vector3(1.7f, 1.3f, 1.2f), new Color(.34f, .19f, .1f));
            CreateCube("Accused Area", new Vector3(5, .5f, 3), new Vector3(2, 1, 1.8f), new Color(.25f, .17f, .1f));
            CreateCube("Court Entrance", new Vector3(0, 2, -6), new Vector3(3, 4, .4f), new Color(.2f, .11f, .06f));
            CreateCube("Gallery Left", new Vector3(-6, .4f, -1.5f), new Vector3(3, .8f, 4), new Color(.3f, .18f, .09f));
            CreateCube("Gallery Right", new Vector3(6, .4f, -1.5f), new Vector3(3, .8f, 4), new Color(.3f, .18f, .09f));
            CreateCube("Evidence Podium", new Vector3(0, .7f, 3), new Vector3(1.4f, 1.4f, 1), new Color(.3f, .18f, .08f));
            CreateCube("Court Back Wall", new Vector3(0, 3, 7), new Vector3(18, 7, .4f), new Color(.48f, .37f, .25f));
        }

        private Transform CreateAnchor(string name, Vector3 position) { var anchor = new GameObject(name).transform; anchor.position = position; return anchor; }
        private static void CreateCube(string name, Vector3 position, Vector3 scale, Color color)
        {
            var cube = GameObject.CreatePrimitive(PrimitiveType.Cube); cube.name = name; cube.transform.position = position; cube.transform.localScale = scale; cube.GetComponent<Renderer>().material.color = color;
        }
    }
}
