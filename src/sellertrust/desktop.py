"""SellerTrust desktop. All protected reads and changes go through Studio."""

import html
import json
import sys
import time
from functools import partial

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .app import EXAMPLES
from .design import Trend, icon, theme
from .studio import Studio

PAGES = [
    "Dashboard",
    "AI Assistant",
    "Orders & disputes",
    "Inventory",
    "Knowledge base",
    "MCP servers",
    "Approvals",
    "Agent activity",
    "Experience memory",
    "Settings",
]
NOTES = [
    "Northstar Market   /   Store A   /   30 June 2026",
    "Investigate one order, product or fictional policy at a time.",
    "Review deliveries and complaint evidence in the fictional store.",
    "30-day sales velocity and replenishment targets by supplier.",
    "Northstar policies are fictional. Local uploads stay in this viewer.",
    "Private SDK sessions and explicitly reviewed connections.",
    "Only simulated proposals can be recorded. Nothing is purchased or sent.",
    "Events from this session, including failed candidate assessments.",
    "Verified corrections for Store A expire after 30 days.",
    "Model and execution choices apply to this desktop session.",
]


def label(text, style="sub"):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setObjectName(style)
    return w


def button(text, action, style=""):
    w = QPushButton(text)
    w.setObjectName(style)
    w.clicked.connect(lambda: action())
    w.setCursor(Qt.CursorShape.PointingHandCursor)
    return w


def field(hint):
    w = QLineEdit()
    w.setPlaceholderText(hint)
    return w


def combo(*values):
    w = QComboBox()
    w.addItems(values)
    return w


def spin(low, high, value):
    w = QSpinBox()
    w.setRange(low, high)
    w.setValue(value)
    return w


def row(layout, *widgets):
    line = QHBoxLayout()
    line.setSpacing(10)
    for w in widgets:
        if w is None:
            line.addStretch()
        else:
            line.addWidget(w)
    layout.addLayout(line)
    return line


def card(parent, stretch=0):
    w = QFrame()
    w.setObjectName("card")
    parent.addWidget(w, stretch)
    box = QVBoxLayout(w)
    box.setContentsMargins(19, 16, 19, 16)
    box.setSpacing(10)
    return box


def table(*headers):
    w = QTableWidget(0, len(headers))
    w.setHorizontalHeaderLabels(headers)
    w.verticalHeader().hide()
    w.verticalHeader().setDefaultSectionSize(42)
    w.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    w.horizontalHeader().setDefaultAlignment(
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    )
    w.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    w.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    w.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    w.setShowGrid(False)
    return w


def fill(w, rows):
    w.setRowCount(len(rows))
    for i, record in enumerate(rows):
        for j, value in enumerate(record):
            item = QTableWidgetItem(str(value))
            item.setToolTip(str(value))
            w.setItem(i, j, item)


class Window(QMainWindow):
    order_table: QTableWidget

    def __init__(self, path=None):
        super().__init__()
        self.studio = Studio(path)
        self.studio.changed.connect(self.receive)
        self.send = self.studio.send
        self.setWindowTitle("SellerTrust AI  /  Seller workspace")
        self.setWindowIcon(icon(6, "#15bca9", 36))
        self.resize(1340, 880)
        self.setMinimumSize(1170, 780)
        self.setStyleSheet(theme())
        self.orders = []
        self.records = []
        self.busy = False
        host = QWidget()
        self.setCentralWidget(host)
        root = QHBoxLayout(host)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        rail = QWidget()
        rail.setObjectName("rail")
        rail.setFixedWidth(228)
        root.addWidget(rail)
        nav = QVBoxLayout(rail)
        nav.setSpacing(5)
        nav.setContentsMargins(15, 26, 15, 20)
        mark = label("")
        mark.setPixmap(icon(6, "#63efd2", 34).pixmap(34, 34))
        row(nav, mark, label("SellerTrust AI", "brand"), None)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.links = []
        self.pages = []
        self.mode_labels = []
        for i, name in enumerate(PAGES):
            if i in (0, 5):
                nav.addSpacing(23)
                nav.addWidget(label("   " + ("WORKSPACE" if not i else "GOVERNANCE"), "section"))
                nav.addSpacing(4)
            if i == 9:
                nav.addStretch()
            b = button("  " + name.replace("&", "&&"), partial(self.go, i), "nav")
            b.setIcon(icon(i))
            b.setIconSize(QSize(19, 19))
            b.setCheckable(True)
            nav.addWidget(b)
            self.links.append(b)
            page = QWidget()
            self.stack.addWidget(page)
            layout = QVBoxLayout(page)
            layout.setContentsMargins(34, 27, 34, 26)
            layout.setSpacing(15)
            mode = label("Simulated inference", "tag")
            self.mode_labels.append(mode)
            row(layout, label(name, "title"), None, mode)
            layout.addWidget(label(NOTES[i]))
            layout.addSpacing(2)
            self.pages.append(layout)
        nav.addSpacing(12)
        nav.addWidget(label("   FICTIONAL STORE  /  A", "section"))
        self.dashboard()
        self.assistant()
        self.business_pages()
        self.knowledge()
        self.servers()
        self.governance()
        self.settings()
        self.go(0)
        self.statusBar().showMessage("Connecting to private services…")
        self.studio.start()

    def go(self, index):
        self.stack.setCurrentIndex(index)
        for i, b in enumerate(self.links):
            b.setChecked(i == index)

    def dashboard(self):
        page = self.pages[0]
        metrics = row(page)
        self.metrics = []
        for title, sub in [
            ("Delivered sales", "All listed orders"),
            ("Open disputes", "Awaiting review"),
            ("Stock alerts", "Below target"),
            ("Approvals", "Pending decisions"),
        ]:
            box = card(metrics, 1)
            box.addWidget(label(title))
            value = label("—", "number")
            self.metrics.append(value)
            box.addWidget(value)
            box.addWidget(label(sub))
        band = row(page)
        chart = card(band, 5)
        row(chart, label("Weekly sales", "headline"), None, label("Last 8 weeks", "tag"))
        self.trend = Trend()
        chart.addWidget(self.trend, 1)
        status = card(band, 3)
        status.addWidget(label("Execution environment", "headline"))
        self.health = label("Connecting…", "tag")
        status.addWidget(self.health)
        status.addWidget(label("Native LangGraph harness"))
        status.addWidget(label("Owner  /  Approval required"))
        status.addStretch()
        status.addWidget(button("Open assistant   →", lambda: self.go(1), "primary"))
        row(
            page,
            label("Disputes needing review", "headline"),
            None,
            button("View all orders", lambda: self.go(2)),
        )
        self.inbox = table("Order", "Product", "Delivered", "Value", "Status")
        self.inbox.doubleClicked.connect(lambda: self.investigate(self.inbox))
        page.addWidget(self.inbox, 1)

    def assistant(self):
        page = self.pages[1]
        self.harness = combo("Native LangGraph")
        row(
            page,
            self.harness,
            None,
            button("Agent activity", lambda: self.go(7)),
            button("Approvals", lambda: self.go(6)),
        )
        for qs in [EXAMPLES[:3], EXAMPLES[3:]]:
            row(page, *[button(q, partial(self.ask, q)) for q in qs], None)
        self.chat = QTextBrowser()
        self.chat.setOpenLinks(False)
        self.chat.setHtml(
            "<h2>What would you like to investigate?</h2>Choose an example or enter a question with an order ID or SKU."
        )
        page.addWidget(self.chat, 1)
        self.progress = label("Ready")
        page.addWidget(self.progress)
        self.input = field("Ask about an order, SKU or policy…")
        self.input.setMaxLength(500)
        self.input.returnPressed.connect(self.ask)
        self.ask_button = button("Investigate", self.ask, "primary")
        self.cancel_button = button("Cancel", lambda: self.send("cancel"))
        self.cancel_button.setEnabled(False)
        row(page, self.input, self.ask_button, self.cancel_button)

    def business_pages(self):
        page = self.pages[2]
        search = field("Search order, product, SKU or status")
        search.textChanged.connect(self.filter_orders)
        row(
            page,
            search,
            button("Investigate selected", lambda: self.investigate(self.order_table), "primary"),
        )
        self.order_table = table("Order", "Product", "SKU", "Delivered", "Value", "Status")
        self.order_table.itemSelectionChanged.connect(self.details)
        self.order_table.doubleClicked.connect(lambda: self.investigate(self.order_table))
        page.addWidget(self.order_table, 1)
        self.detail = label("Select an order to inspect the complaint.")
        card(page).addWidget(self.detail)
        page = self.pages[3]
        self.stock = table(
            "SKU", "Product", "Stock", "Units/day", "Cover (d)", "Supplier", "Lead (d)", "Reorder"
        )
        self.stock.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.stock.horizontalHeader().setSectionResizeMode(
            5, QHeaderView.ResizeMode.ResizeToContents
        )
        page.addWidget(self.stock, 1)
        row(
            page,
            label("Target includes 14 days of buffer."),
            None,
            button("Analyze margin", lambda: self.stock_action("Profit")),
            button("Review coverage", lambda: self.stock_action("Stock")),
            button("Propose restock", lambda: self.stock_action("Propose"), "primary"),
        )

    def knowledge(self):
        page = self.pages[4]
        box = card(page)
        self.size_box = spin(100, 4000, 1000)
        self.overlap = spin(0, 2000, 200)
        self.k = spin(1, 10, 3)
        self.embedding = combo("Local vectors", "text-embedding-3-small")
        row(
            box,
            label("Characters"),
            self.size_box,
            label("Overlap"),
            self.overlap,
            label("Top k"),
            self.k,
            self.embedding,
            button("Rebuild", lambda: self.index("rebuild"), "primary"),
        )
        self.uploads = combo()
        row(
            box,
            button("Import Markdown / PDF", lambda: self.index("add")),
            self.uploads,
            button("Remove", lambda: self.index("remove")),
            None,
        )
        box.addWidget(
            label(
                "Apply top k in Settings. Hosted embeddings use bundled policies only. Viewer search stays local."
            )
        )
        self.query = field("Search passages, e.g. defective laptop")
        self.query.returnPressed.connect(lambda: self.send("search", self.query.text()))
        row(
            page,
            self.query,
            button("Retrieve", lambda: self.send("search", self.query.text()), "primary"),
        )
        self.docs = QPlainTextEdit()
        self.docs.setReadOnly(True)
        page.addWidget(self.docs, 1)

    def servers(self):
        page = self.pages[5]
        self.cards = {}
        grid = QGridLayout()
        page.addLayout(grid)
        for i, name in enumerate(["Orders", "Knowledge", "Inventory", "Finance"]):
            line = QHBoxLayout()
            grid.addLayout(line, i // 2, i % 2)
            box = card(line)
            row(box, label(name, "headline"), None, label("Private MCP", "tag"))
            text = label("Connecting…")
            text.setWordWrap(True)
            self.cards[name] = text
            box.addWidget(text)
        row(
            page,
            label("Owner permissions  /  Reviewed list only"),
            None,
            button("Test private sessions", lambda: self.send("refresh")),
        )
        box = card(page)
        box.addWidget(label("Register a policy mirror", "headline"))
        box.addWidget(
            label("Only register trusted HTTPS servers. The probe checks the public RET policy.")
        )
        self.endpoint = field("https://host/mcp or stdio")
        self.peers = combo()
        self.peer_secret = field("Local stdio token")
        self.peer_secret.setEchoMode(QLineEdit.EchoMode.Password)
        row(
            box,
            self.endpoint,
            button("Register", lambda: self.send("register", self.endpoint.text().strip())),
        )
        row(box, self.peers, self.peer_secret, button("Test connection", self.probe, "primary"))
        self.mirror = QCheckBox("Verify top policy ID with this mirror after testing")
        row(box, self.mirror, None, button("Disconnect", lambda: self.send("disconnect")))
        self.probe_status = label("No remote capabilities forwarded.")
        box.addWidget(self.probe_status)
        page.addStretch()

    def governance(self):
        page = self.pages[6]
        self.review = table("Operation", "Requested by", "Target", "Units", "Decision")
        self.review.itemSelectionChanged.connect(self.show_request)
        page.addWidget(self.review, 1)
        box = card(page)
        self.request = label("No pending proposals.")
        self.request.setWordWrap(True)
        self.request.setMinimumHeight(65)
        box.parentWidget().setMinimumHeight(168)
        box.addWidget(self.request)
        self.decisions = [
            button(
                state.title(),
                partial(self.respond, state),
                "primary" if state == "approved" else "",
            )
            for state in ("cancelled", "denied", "approved")
        ]
        for b, title in zip(
            self.decisions, ["Cancel request", "Deny", "Approve simulation"], strict=True
        ):
            b.setText(title)
            b.setEnabled(False)
        row(box, *self.decisions, None, button("Return to assistant", lambda: self.go(1)))
        page = self.pages[7]
        self.timeline = table("Time", "Event", "Summary")
        for col, width in [(0, 110), (1, 145)]:
            self.timeline.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            self.timeline.setColumnWidth(col, width)
        self.timeline.verticalHeader().setDefaultSectionSize(36)
        self.timeline.setWordWrap(False)
        self.timeline.itemSelectionChanged.connect(self.inspect_event)
        page.addWidget(self.timeline, 3)
        page.addWidget(label("Selected event", "headline"))
        self.activity = QPlainTextEdit()
        self.activity.setReadOnly(True)
        self.activity.setMaximumBlockCount(3000)
        page.addWidget(self.activity, 2)
        row(
            page,
            button("Clear view", self.clear_view),
            None,
            button("Back to assistant", lambda: self.go(1)),
        )
        page = self.pages[8]
        self.lessons = table("Task", "Policy version", "Outcome", "Expires")
        page.addWidget(self.lessons)
        self.lesson = label("No verified corrections.")
        self.lesson.setWordWrap(True)
        card(page).addWidget(self.lesson)
        row(
            page,
            button("Reset memory", lambda: self.send("clear")),
            None,
            button("Investigate O-1001", lambda: self.ask(EXAMPLES[0]), "primary"),
        )
        page.addStretch()

    def clear_view(self):
        self.timeline.setRowCount(0)
        self.activity.clear()

    def inspect_event(self):
        item = self.timeline.item(self.timeline.currentRow(), 2)
        if item:
            self.activity.setPlainText(item.data(Qt.ItemDataRole.UserRole))

    def log_event(self, e):
        value = e.value
        summary = str(value)
        if e.kind == "assessment":
            summary = (
                value["recommendation"].replace("_", " ").title()
                + "   /   "
                + value["justification"]
            )
        elif e.kind == "reflexion":
            summary = f"Retry {value['attempt']}   /   {value['correction']}"
        elif e.kind == "votes":
            summary = (
                ", ".join(f"{n} × {d}" for d, n in value["counts"].items())
                + f"   /   {value['agreement']:.0%} agreement"
            )
        elif e.kind == "usage":
            summary = f"{value['tools']} tools   /   {value['models']} model calls   /   {value['tokens']} tokens   /   {value['ms']} ms"
        elif isinstance(value, dict):
            summary = "   ·   ".join(f"{k}  {v}" for k, v in value.items())
        if self.timeline.rowCount() >= 500:
            self.timeline.removeRow(0)
        i = self.timeline.rowCount()
        self.timeline.insertRow(i)
        for j, text in enumerate([time.strftime("%H:%M:%S"), e.kind.title(), summary]):
            item = QTableWidgetItem(text)
            if j == 2:
                details = (
                    json.dumps(value, ensure_ascii=False, indent=2)
                    if isinstance(value, dict)
                    else summary
                )
                item.setData(Qt.ItemDataRole.UserRole, details)
            self.timeline.setItem(i, j, item)
        self.timeline.selectRow(i)
        self.timeline.scrollToBottom()

    def settings(self):
        page = self.pages[9]
        box = card(page)
        form = QFormLayout()
        form.setSpacing(10)
        box.addLayout(form)
        self.mode = combo("Offline · simulated", "Live · OpenAI")
        self.model = field("Model")
        self.model.setText("gpt-4.1-mini")
        self.key = field("Leave blank to reuse the OS keyring")
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.tools = spin(1, 40, 16)
        self.models = spin(1, 80, 32)
        self.samples = spin(1, 9, 5)
        self.threshold = spin(50, 100, 60)
        self.retries = spin(0, 2, 2)
        for name, w in [
            ("Harness", combo("Native LangGraph")),
            ("Inference", self.mode),
            ("OpenAI model", self.model),
            ("API key", self.key),
            ("Tool budget", self.tools),
            ("Model budget", self.models),
            ("Refund samples", self.samples),
            ("Agreement %", self.threshold),
            ("Recovery retries", self.retries),
        ]:
            form.addRow(name, w)
        dark = QCheckBox("Dark theme")
        dark.toggled.connect(lambda on: self.setStyleSheet(theme(on)))
        row(
            box,
            dark,
            None,
            button("MCP configuration", lambda: self.go(5)),
            button("Apply settings", self.configure, "primary"),
        )
        note = label(
            "Live mode sends scoped observations to OpenAI and can incur costs. Entered keys are saved in the OS keyring. Owner access is local. Simulated writes always require review."
        )
        note.setWordWrap(True)
        page.addWidget(note)
        page.addStretch()

    def configure(self):
        self.send(
            "configure",
            (
                dict(
                    mode="live" if self.mode.currentIndex() else "offline",
                    model=self.model.text(),
                    tools=self.tools.value(),
                    models=self.models.value(),
                    samples=self.samples.value(),
                    threshold=self.threshold.value() / 100,
                    retries=self.retries.value(),
                    k=self.k.value(),
                ),
                self.key.text(),
            ),
        )
        self.key.clear()

    def probe(self):
        self.probe_status.setText("Testing…")
        self.send(
            "test", (self.peers.currentText(), self.peer_secret.text(), self.mirror.isChecked())
        )
        self.peer_secret.clear()

    def index(self, action):
        path = self.uploads.currentText()
        if action == "add":
            path = QFileDialog.getOpenFileName(
                self, "Import local reference", "", "Documents (*.md *.pdf)"
            )[0]
            if not path:
                return
        self.send(
            "index",
            (
                action,
                path,
                self.size_box.value(),
                self.overlap.value(),
                self.embedding.currentIndex() == 1,
            ),
        )

    def details(self):
        i = self.order_table.currentRow()
        if i >= 0 and (item := self.order_table.item(i, 0)):
            self.send("detail", item.text())

    def filter_orders(self, q):
        fill(
            self.order_table,
            [
                (
                    o["order_id"],
                    o["product"],
                    o["sku"],
                    o["delivered"],
                    f"${o['price'] / 100:,.2f}",
                    o["status"].title(),
                )
                for o in self.orders
                if q.lower() in " ".join(map(str, o.values())).lower()
            ],
        )
        self.order_table.selectRow(0)

    def stock_action(self, action):
        i = self.stock.currentRow()
        if i >= 0:
            sku = self.stock.item(i, 0).text()
            n = int(self.stock.item(i, 7).text())
            if action == "Propose" and n == 0:
                self.statusBar().showMessage("Stock already meets target.")
                return
            self.ask(f"Propose {n} units for {sku}" if action == "Propose" else f"{action} {sku}")

    def investigate(self, w):
        if w.currentRow() >= 0:
            self.ask("Investigate " + w.item(w.currentRow(), 0).text())

    def ask(self, q=None):
        q = q or self.input.text().strip()
        if not q or self.busy or not self.studio.ready:
            return
        self.go(1)
        self.busy = True
        self.ask_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.chat.append(f'<h3 style="color:#159e90">{html.escape(q)}</h3>')
        self.input.clear()
        self.progress.setText("Investigating…")
        self.send("ask", q)

    def show_request(self):
        i = self.review.currentRow()
        if not 0 <= i < len(self.records):
            return
        a, status = self.records[i]
        self.request.setText(
            f"{a['actor']} · Store {a['seller']} · {a['tool']} {a['arguments']}\nRecord this proposal in local history only. No supplier contact or stock change.  /  {status}"
        )
        for b in self.decisions:
            b.setEnabled(status == "pending")

    def respond(self, state):
        i = self.review.currentRow()
        if i >= 0:
            self.send("respond", (self.records[i][0]["id"], state))

    def receive(self, op, v):
        if op == "snapshot":
            self.orders, stock, services = v
            self.health.setText(f"{len(services)} MCP services online")
            opened = [o for o in self.orders if o["status"] == "open"]
            for w, x in zip(
                self.metrics[:3],
                [
                    f"${sum(o['price'] for o in self.orders) / 100:,.0f}",
                    len(opened),
                    sum(bool(s["reorder"]) for s in stock),
                ],
                strict=True,
            ):
                w.setText(str(x))
            self.trend.values = [
                sum(o["price"] for o in self.orders if o["age"] // 7 == i) / 100
                for i in reversed(range(8))
            ]
            self.trend.update()
            fill(
                self.inbox,
                [
                    (
                        o["order_id"],
                        o["product"],
                        o["delivered"],
                        f"${o['price'] / 100:,.2f}",
                        "Open",
                    )
                    for o in opened
                ],
            )
            self.filter_orders("")
            fill(
                self.stock,
                [
                    tuple(
                        s[k]
                        for k in (
                            "sku",
                            "product",
                            "stock",
                            "velocity",
                            "coverage",
                            "supplier",
                            "lead_days",
                            "reorder",
                        )
                    )
                    for s in stock
                ],
            )
            self.stock.selectRow(0)
            for name, tools in services.items():
                self.cards[name].setText("  ·  ".join(tools))
            self.statusBar().showMessage(
                "Connected    /    Fictional Northstar Market    /    Double-click an order to investigate"
            )
        elif op == "detail":
            order, c = v
            self.detail.setText(
                f"{order}  /  Complaint history    ·    {c['category'].replace('_', ' ')}    ·    evidence {c['evidence']}"
                if c["category"] != "none"
                else f"{order}  /  No complaint recorded"
            )
        elif op == "event":
            e = v
            if e.kind != "answer":
                self.log_event(e)
            if e.kind in ("answer", "sources", "error", "cancelled", "start"):
                content = html.escape(e.value).replace("\n", "<br>")
                if e.kind == "sources":
                    content = "<b>Fictional sources</b>   " + content
                if e.kind == "start":
                    content = "<i>" + content + "</i>"
                self.chat.append(content)
            if e.kind == "request":
                self.progress.setText("Requesting " + e.value)
            if e.kind == "approval":
                self.go(6)
            if e.kind == "usage":
                self.progress.setText(
                    f"{v.value['tools']} tools   /   {v.value['models']} model calls   /   {v.value['ms']} ms"
                )
        elif op == "idle":
            self.busy = False
            self.ask_button.setEnabled(True)
            self.cancel_button.setEnabled(False)
        elif op == "approvals":
            self.records = v
            self.metrics[3].setText(str(sum(s == "pending" for _, s in v)))
            fill(
                self.review,
                [
                    (
                        a["tool"],
                        a["actor"],
                        json.loads(a["arguments"])["sku"],
                        json.loads(a["arguments"])["quantity"],
                        s,
                    )
                    for a, s in v
                ],
            )
            self.review.selectRow(0)
            self.show_request()
        elif op == "memory":
            fill(
                self.lessons,
                [
                    (
                        r["task"],
                        r["version"],
                        "Verified",
                        time.strftime("%Y-%m-%d", time.localtime(r["expires"])),
                    )
                    for r in v
                ],
            )
            self.lesson.setText(v[0]["lesson"] if v else "No verified corrections.")
        elif op == "documents":
            self.docs.setPlainText(
                "\n\n".join(
                    f"{r['source']}   /   {r['version']}   /   §{r['part'] + 1}   /   {r['score']:.3f}\n{r['text']}"
                    for r in v
                )
            )
        elif op in ("uploads", "peers"):
            w = getattr(self, op)
            w.clear()
            w.addItems(v)
        elif op == "mode":
            for badge in self.mode_labels:
                badge.setText(v)
            self.statusBar().showMessage("Settings applied")
        elif op == "test":
            self.probe_status.setText(v)
        else:
            self.statusBar().showMessage(v)
            if op == "error":
                self.probe_status.setText(v)

    def closeEvent(self, event):
        self.studio.stop()
        super().closeEvent(event)


def launch():
    app = QApplication(sys.argv)
    window = Window()
    window.show()
    app.exec()
