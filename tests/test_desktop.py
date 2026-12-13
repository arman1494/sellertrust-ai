import os
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_studio(tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QAbstractItemView, QApplication

    from sellertrust.design import theme
    from sellertrust.desktop import EXAMPLES, Window

    app = QApplication.instance() or QApplication([])
    if os.name == "nt":
        from PySide6.QtGui import QFontDatabase

        for font in ["segoeui", "segoeuib", "seguisb"]:
            QFontDatabase.addApplicationFont(
                str(Path(os.environ["WINDIR"]) / "Fonts" / (font + ".ttf"))
            )
    w = Window(tmp_path)
    w.show()

    def wait(check):
        deadline = time.monotonic() + 15
        while not check():
            app.processEvents()
            time.sleep(0.01)
            assert time.monotonic() < deadline, w.statusBar().currentMessage()

    def capture(name):
        app.processEvents()
        if os.getenv("SELLERTRUST_CAPTURE") == "1":
            out = Path("docs/screenshots")
            out.mkdir(parents=True, exist_ok=True)
            assert w.grab().save(str(out / (name + ".png")))

    try:
        wait(lambda: len(w.orders) == 60)
        assert w.stock.item(0, 0).text() == "SKU-01"
        assert w.stock.item(1, 0).text() == "SKU-02"
        capture("dashboard")
        w.ask(EXAMPLES[0])
        wait(lambda: not w.busy)
        assert "repair or replacement" in w.chat.toPlainText()
        assert "DEF" in w.chat.toPlainText()
        retries = w.timeline.findItems("Reflexion", Qt.MatchFlag.MatchExactly)
        assert len(retries) == 1
        capture("assistant")
        w.go(7)
        w.timeline.selectRow(retries[0].row())
        w.timeline.scrollToItem(retries[0], QAbstractItemView.ScrollHint.PositionAtCenter)
        assert "missing defect exception" in w.activity.toPlainText()
        capture("activity")
        w.ask(EXAMPLES[-1])
        wait(lambda: bool(w.records))
        assert w.stack.currentIndex() == 6
        capture("approval")
        w.respond("approved")
        wait(lambda: not w.busy)
        assert w.records[0][1] == "approved"
        w.setStyleSheet(theme(True))
        for i in range(10):
            w.go(i)
            app.processEvents()
            if i == 3:
                capture("inventory")
    finally:
        w.close()
        app.processEvents()
    assert not w.studio.worker_thread.is_alive()
