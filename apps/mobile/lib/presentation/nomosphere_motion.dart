import 'package:flutter/material.dart';
import 'package:video_player/video_player.dart';

/// The moving courtroom picture (Discover and the Simulation tab). A still poster shows first, and stays if the video cannot play.
class NomosphereMotion extends StatefulWidget {
  const NomosphereMotion({super.key});
  @override
  State<NomosphereMotion> createState() => NomosphereMotionState();
}

class NomosphereMotionState extends State<NomosphereMotion> with WidgetsBindingObserver {
  // D-336: a phone-sized encode (720p H.264, ~0.6 MB) instead of the 4K master, which froze an emulator decoding
  // it in software. It is decoded only while the card is on screen and the app is in front; one controller is kept
  // for the life of the page, so scrolling back resumes it without opening the file again.
  static const _asset = 'assets/video/nomosphere_courtroom_720p.mp4';
  VideoPlayerController? _video;
  ScrollPosition? _scroll;
  bool _ready = false, _onScreen = false, _foreground = true;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _scroll?.removeListener(_track);
    _scroll = Scrollable.maybeOf(context)?.position;
    _scroll?.addListener(_track);
    WidgetsBinding.instance.addPostFrameCallback((_) => _track());
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    _foreground = state == AppLifecycleState.resumed;
    _apply();
  }

  void _track() {
    if (!mounted) return;
    final box = context.findRenderObject() as RenderBox?;
    if (box == null || !box.attached || !box.hasSize) return;
    final top = box.localToGlobal(Offset.zero).dy;
    final seen = top < MediaQuery.sizeOf(context).height && top + box.size.height > 0;
    if (seen != _onScreen) {
      _onScreen = seen;
      _apply();
    }
  }

  void _apply() {
    // reduced motion (docs/12): the poster only, and the video is never opened
    if (!mounted || MediaQuery.disableAnimationsOf(context)) return;
    final want = _onScreen && _foreground;
    final video = _video;
    if (video == null) {
      if (want) _open();
      return;
    }
    if (!_ready) return;
    want ? video.play() : video.pause();
  }

  void _open() {
    final video = _video = VideoPlayerController.asset(_asset,
        videoPlayerOptions: VideoPlayerOptions(mixWithOthers: true));
    video.initialize().then((_) async {
      await video.setVolume(0);
      await video.setLooping(true);
      if (!mounted) return;
      setState(() => _ready = true);
      _apply();
    }).catchError((Object e) {
      // keep the poster; say why in the console
      // ignore: avoid_print
      print('Nomosphere video could not play: $e');
    });
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _scroll?.removeListener(_track);
    _video?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Stack(
    fit: StackFit.expand,
    children: [
      Image.asset(
        'assets/images/nomosphere_courtroom_poster.jpg',
        fit: BoxFit.cover,
        filterQuality: FilterQuality.high,
        semanticLabel: 'A view of the Nomosphere courtroom',
      ),
      if (_ready && _video != null)
        FittedBox(
          fit: BoxFit.cover,
          clipBehavior: Clip.hardEdge,
          child: SizedBox(
            width: _video!.value.size.width,
            height: _video!.value.size.height,
            child: VideoPlayer(_video!),
          ),
        ),
    ],
  );
}
