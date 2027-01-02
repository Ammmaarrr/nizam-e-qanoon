using UnityEngine;

namespace NizamEQanoon.Unity
{
    // The back of the court (D-430). The authored room stops at the public benches: nothing stood behind them, which no one saw while
    // the player was always counsel. The judge looks straight at it, so there is now a wall: panelling, the double doors the public
    // and the parties come in by, two notice boards and a pair of lamps.
    public static partial class CourtroomSetDressing
    {
        public const float RearWallZ = -15f;

        private static void CreateRearWall()
        {
            // Built as a wall seen from -z with its face at z 0, then turned round to face the bench.
            var root = new GameObject("Rear Wall").transform;
            var plaster = Mat(new Color(.80f, .76f, .68f), .12f); plaster.name = "Rear Plaster";
            Box("Rear Wall Face", root, new Vector3(0f, 5.1f, .125f), new Vector3(22f, 10.2f, .25f), plaster);
            var body = WoodMat(new Color(.50f, .34f, .21f), .24f); var trim = WoodMat(new Color(.34f, .21f, .12f), .36f); var field = WoodMat(new Color(.58f, .40f, .25f), .22f);
            foreach (var side in new[] { -1f, 1f })
            {
                const float inner = 1.62f, outer = 10.7f; var middle = side * (inner + outer) / 2f; var length = outer - inner;
                WoodBox("Rear Wainscot", root, new Vector3(middle, .75f, -.03f), new Vector3(length, 1.5f, .06f), body);
                WoodBox("Rear Skirting", root, new Vector3(middle, .09f, -.075f), new Vector3(length, .18f, .05f), trim);
                WoodBox("Rear Dado", root, new Vector3(middle, 1.52f, -.08f), new Vector3(length, .07f, .12f), trim);
                for (var bay = 0; bay < 6; bay++) RaisedPanel(root, new Vector3(side * (inner + .757f + bay * 1.513f), .82f, -.06f), new Vector2(1.26f, .96f), trim, field);
                WoodBox("Rear Picture Rail", root, new Vector3(middle, 3.55f, -.03f), new Vector3(length, .07f, .06f), trim);
                foreach (var x in new[] { 2.05f, 6.35f, 10.55f }) { Box("Rear Plaster Pilaster", root, new Vector3(side * x, 5.75f, -.06f), new Vector3(.62f, 8.3f, .12f), plaster); Box("Rear Plaster Capital", root, new Vector3(side * x, 9.55f, -.10f), new Vector3(.84f, .22f, .2f), plaster); }
                NoticeBoard(root, new Vector3(side * 4.2f, 2.55f, 0f), side > 0 ? 5 : 17);
                WallLamp(root, new Vector3(side * 6.35f, 3.0f, -.13f));
            }
            Box("Rear Cornice", root, new Vector3(0f, 9.83f, -.16f), new Vector3(21.8f, .34f, .32f), plaster);
            Doors(root, body, trim, field);
            root.SetPositionAndRotation(new Vector3(0f, 0f, RearWallZ), Quaternion.Euler(0f, 180f, 0f));
        }

        private static void Doors(Transform root, Material body, Material trim, Material field)
        {
            foreach (var side in new[] { -1f, 1f })
            {
                WoodBox("Rear Door Post", root, new Vector3(side * 1.36f, 1.9f, -.09f), new Vector3(.34f, 3.8f, .20f), trim);
                WoodBox("Rear Door Leaf", root, new Vector3(side * .59f, 1.38f, -.045f), new Vector3(1.16f, 2.76f, .07f), body);
                RaisedPanel(root, new Vector3(side * .59f, .74f, -.08f), new Vector2(.86f, .92f), trim, field);
                RaisedPanel(root, new Vector3(side * .59f, 1.98f, -.08f), new Vector2(.86f, 1.20f), trim, field);
                Box("Rear Kick Plate", root, new Vector3(side * .59f, .15f, -.083f), new Vector3(1.02f, .2f, .006f), Mat(Gilt, .52f, .8f));
                Cylinder("Rear Door Pull", root, new Vector3(side * .13f, 1.25f, -.14f), new Vector3(.028f, .24f, .028f), Mat(Gilt, .68f, .85f));
                foreach (var y in new[] { 1.04f, 1.46f }) { var stay = Cylinder("Rear Door Pull Stay", root, new Vector3(side * .13f, y, -.11f), new Vector3(.018f, .035f, .018f), Mat(Gilt, .6f, .85f)).transform; stay.localRotation = Quaternion.Euler(90f, 0f, 0f); }
            }
            WoodBox("Rear Door Rail", root, new Vector3(0f, 2.86f, -.08f), new Vector3(2.4f, .16f, .16f), trim);
            // The corridor's light comes through the frosted fanlight.
            var glass = Mat(new Color(.80f, .84f, .80f), .55f); glass.name = "Rear Fanlight Glass"; glass.SetColor("_EmissionColor", new Color(.85f, .92f, 1f) * .55f); glass.EnableKeyword("_EMISSION");
            Box("Rear Fanlight", root, new Vector3(0f, 3.28f, -.02f), new Vector3(2.36f, .72f, .02f), glass);
            foreach (var x in new[] { -.6f, 0f, .6f }) WoodBox("Rear Fanlight Bar", root, new Vector3(x, 3.28f, -.05f), new Vector3(.05f, .72f, .05f), trim);
            WoodBox("Rear Door Header", root, new Vector3(0f, 3.86f, -.12f), new Vector3(3.3f, .34f, .26f), trim);
            WoodBox("Rear Door Cap", root, new Vector3(0f, 4.08f, -.16f), new Vector3(3.6f, .10f, .36f), trim);
        }

        private static void NoticeBoard(Transform root, Vector3 centre, int seed)
        {
            // The cause list and the day's notices: paper on green baize, too far off to read, so nothing is written on them.
            var random = new System.Random(seed); float Range(float min, float max) => min + (float)random.NextDouble() * (max - min);
            WoodBox("Notice Frame", root, centre + new Vector3(0f, 0f, -.03f), new Vector3(1.9f, 1.3f, .06f), WoodMat(new Color(.30f, .17f, .10f), .4f));
            var baize = Mat(new Color(.07f, .22f, .13f), .05f); baize.name = "Notice Baize Fabric"; Box("Notice Baize", root, centre + new Vector3(0f, 0f, -.062f), new Vector3(1.74f, 1.14f, .006f), baize);
            var paper = new[] { Mat(new Color(.93f, .91f, .84f), .08f), Mat(new Color(.88f, .84f, .72f), .08f), Mat(new Color(.86f, .90f, .93f), .08f) }; foreach (var sheet in paper) sheet.name = "Notice Paper";
            var pin = Mat(new Color(.7f, .1f, .08f), .6f);
            for (var index = 0; index < 11; index++)
            {
                var place = centre + new Vector3(-.68f + index % 6 * .272f + Range(-.03f, .03f), index < 6 ? Range(.20f, .30f) : Range(-.32f, -.22f), -.068f - index * .0004f);
                Box("Notice", root, place, new Vector3(.21f, .297f, .001f), paper[random.Next(paper.Length)]).transform.localRotation = Quaternion.Euler(Range(-2f, 0f), 0f, Range(-3f, 3f));
                Sphere("Notice Pin", root, place + new Vector3(0f, .13f, -.006f), Vector3.one * .014f, pin);
            }
        }

        private static void WallLamp(Transform root, Vector3 centre)
        {
            Box("Rear Lamp Back", root, centre + new Vector3(0f, -.04f, 0f), new Vector3(.14f, .56f, .05f), Mat(Gilt * .7f, .5f, .8f));
            var glass = Mat(new Color(1f, .80f, .52f), .3f); glass.name = "Warm_Glass rear"; glass.EnableKeyword("_EMISSION"); glass.SetColor("_EmissionColor", new Color(1f, .62f, .28f));
            Box("Rear Lamp Shade", root, centre + new Vector3(0f, .02f, -.09f), new Vector3(.24f, .44f, .13f), glass);
        }
    }
}
