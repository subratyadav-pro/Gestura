"""Opt-in Windows webcam/MediaPipe/OpenCV integration test.
Run directly from repository root: python tests/test_module_loader_hardware.py
No cursor control, no configuration changes. Keep the webcam unobstructed.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.mode import GesturaMode
from app.module_loader import ModuleLoader
from plugins.plugin_config import PluginConfig
from plugins.plugin_registry import PluginRegistry
from plugins.plugin_discovery import PluginDiscovery
from plugins.dependency_resolver import DependencyResolver
from plugins.plugin_loader import PluginLoader
from plugins.plugin_manager import PluginManager


class TestLandmarkTracker:
    """Test adapter only: FrameProcessor needs the index tip in HAND_GESTURE."""
    def get_hand_position(self, result, i, hand_landmarks):
        return hand_landmarks, hand_landmarks.landmark[8]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def prepare():
    config = PluginConfig(ROOT / 'config' / 'plugins.yaml')
    config.load()
    registry = PluginRegistry()
    manager = PluginManager(registry, PluginDiscovery(ROOT / 'plugins' / 'manifests'),
                            DependencyResolver(registry), PluginLoader())
    manager.discover_plugins()
    roots = config.get_required_plugins(GesturaMode.HAND_GESTURE)
    order = manager.resolve_plugins(roots)
    require(set(order) == {'camera', 'hand', 'overlay'},
            f'Unexpected hardware plan: {order}')
    for pid in order:
        require(config.is_plugin_enabled(pid), f'Plugin not enabled: {pid}')
    factories = manager.prepare_plugins(roots)
    require(tuple(factories) == order, 'Factory order differs from resolved order')
    return factories, {pid: manager.get_plugin(pid).dependencies for pid in order}


def run_cycle(loader, factories, dependencies, number, seconds):
    from core.frame_processor import FrameProcessor
    import cv2
    print(f'\nCycle {number}: loading actual plugins', flush=True)
    modules = None
    raw_capture = None
    try:
        modules = loader.load_modules(factories, dependencies)
        require(modules is not None, 'Module loading failed')
        camera, hand, overlay = (modules[p] for p in ('camera', 'hand', 'overlay'))
        raw_capture = camera.camera
        require(camera.is_opened(), 'Camera not open')
        require(hand.hands is not None, 'Hand detector not initialized')
        require(overlay.window_initialized, 'Overlay not initialized')
        processor = FrameProcessor(GesturaMode.HAND_GESTURE, hand,
                                   TestLandmarkTracker(), None, overlay)
        frames = detected = misses = 0
        processing = 0.0
        start = time.perf_counter()
        print('Show your hand to the camera. Press Q in the Gestura window to end this cycle.', flush=True)
        while time.perf_counter() - start < seconds:
            ok, frame = camera.read()
            if not ok or frame is None or frame.size == 0:
                misses += 1
                require(misses < 30, '30 consecutive camera reads failed')
                time.sleep(0.03)
                continue
            misses = 0
            tick = time.perf_counter()
            output = processor.process_frame(frame)
            processing += time.perf_counter() - tick
            require(output is not None and output.shape == frame.shape, 'Invalid processed frame')
            result = hand.get_result()
            if result is not None and result.multi_hand_landmarks:
                detected += 1
            require(overlay.show_frame(output) is True, 'Overlay display failed')
            frames += 1
            if overlay.check_exit():
                break
        elapsed = time.perf_counter() - start
        require(frames > 0, 'No frames processed')
        print(f'Frames: {frames}; hand-positive frames: {detected}; elapsed: {elapsed:.2f}s')
        print(f'FPS: {frames / elapsed:.2f}; mean processing: {processing / frames * 1000:.2f} ms')
        if not detected:
            print('WARNING: no hand detected; landmark drawing not verified in this cycle.')
        return detected, modules
    finally:
        success = loader.unload_modules()
        require(success is True, f'Cleanup failed; retained: {tuple(loader.get_loaded_modules())}')
        require(not loader.has_loaded_modules(), 'Modules still retained')
        require(not loader._dependencies and not loader._initialized_modules, 'Runtime metadata remains')
        if modules is not None:
            require(not camera.is_opened() and camera.camera is None, 'Camera state not released')
            require(raw_capture is not None and not raw_capture.isOpened(), 'Capture handle still open')
            require(hand.hands is None and hand.result is None and hand.frame is None,
                    'Hand detector state not cleared')
            require(not overlay.window_initialized, 'Overlay state not cleared')
            cv2.waitKey(1)
        print(f'Cycle {number}: cleanup PASS', flush=True)


def main():
    factories, dependencies = prepare()
    loader = ModuleLoader()
    previous = None
    total_detected = 0
    for number, seconds in enumerate((10, 5, 5), 1):
        detected, modules = run_cycle(loader, factories, dependencies, number, seconds)
        if previous is not None:
            require(all(modules[p] is not previous[p] for p in modules), 'Reused module instance')
        previous = modules
        total_detected += detected
        time.sleep(0.5)
    print('\nPASS: three real hardware load/process/unload cycles')
    if total_detected:
        print(f'PASS: hand landmarks detected in {total_detected} frames')
    else:
        print('INCOMPLETE: hand landmark detection not observed; repeat with hand visible.')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
