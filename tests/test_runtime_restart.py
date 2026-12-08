"""Test repeated asynchronous runtime sessions."""

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer

from app.runtime_controller import RuntimeController
from app.application_state import ApplicationState
from app.mode import GesturaMode


app = QApplication([])
app.setQuitOnLastWindowClosed(False)

controller = RuntimeController()

results = []
TOTAL_CYCLES = 3

stop_timer = QTimer()
stop_timer.setSingleShot(True)
stop_timer.timeout.connect(controller.request_stop)


def start_cycle():
    print(f"\n{'=' * 50}")
    print(f"Starting cycle: {len(results) + 1}")
    print(f"{'=' * 50}")

    accepted = controller.start(GesturaMode.HAND_GESTURE, False)

    print("Start accepted:", accepted)

    if accepted:
        stop_timer.start(8000)
    else:
        print("ERROR: Startup rejected")
        app.exit(1)


def completed(result):
    stop_timer.stop()

    state = controller.get_state()
    busy = controller.is_busy()

    passed = result and state is ApplicationState.CLOSED and not busy
    results.append(passed)

    print("Cycle completed:", len(results))
    print("Result:", result)
    print("State:", state)
    print("Busy:", busy)
    print("Test passed:", passed)

    if len(results) < TOTAL_CYCLES:
        QTimer.singleShot(500, start_cycle)
    else:
        app.quit()


def cleanup_failed(message):
    print("CLEANUP FAILED:", message)
    print("Attempting cleanup retry...")
    QTimer.singleShot(1000, controller.retry_cleanup)


controller.finished.connect(completed)
controller.error.connect(lambda message: print("ERROR:", message))
controller.cleanup_failed.connect(cleanup_failed)

QTimer.singleShot(0, start_cycle)

exit_code = app.exec()

print(f"\n{'=' * 50}")
print("FINAL TEST REPORT")
print(f"{'=' * 50}")

print("Total planned:", TOTAL_CYCLES)
print("Total executed:", len(results))
print("Passed:", results.count(True))
print("Failed:", results.count(False))
print("Results:", results)
print("Final state:", controller.get_state())
print("Controller busy:", controller.is_busy())

if exit_code == 0 and len(results) == TOTAL_CYCLES and all(results):
    print("ALL RUNTIME RESTART TESTS PASSED")
else:
    print("RUNTIME RESTART TEST FAILED")
    raise SystemExit(1)