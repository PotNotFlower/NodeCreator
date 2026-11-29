import json
import math
import copy
import tkinter as tk
from tkinter import filedialog, messagebox


BG, PANEL, NODE, TEXT = "#10131a", "#191e28", "#202735", "#eef3fb"
NODE_W = 210


class SequenceEditor:
    def __init__(self, root):
        self.root = root
        root.title("Конструктор последовательностей")
        root.geometry("1240x740")
        root.configure(bg=BG)
        self.nodes, self.links, self.seq = {}, [], 0
        self.selected = self.drag = self.pending = None
        self.right_connect = False
        self.left_connect = False
        self.selected_link, self.bends = None, {}
        self.link_anchors, self.pending_anchor = {}, None
        self.undo_stack, self.redo_stack = [], []
        self.mouse_pos = None
        self.loading = False

        bar = tk.Frame(root, bg=PANEL, padx=12, pady=10)
        bar.pack(fill="x", padx=16, pady=14)
        tk.Label(bar, text="ПОСЛЕДОВАТЕЛЬНОСТЬ ДЕЙСТВИЙ", fg=TEXT, bg=PANEL,
                 font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 18))
        self.button(bar, "＋ Действие", self.add_action).pack(side="left", padx=4)
        self.button(bar, "↻ Цикл", self.add_loop).pack(side="left", padx=4)
        self.button(bar, "Показать порядок", self.show_sequence, "#287c64").pack(side="left", padx=4)
        self.button(bar, "Сохранить", self.save).pack(side="right", padx=4)
        self.button(bar, "Открыть", self.load).pack(side="right", padx=4)

        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        self.canvas = tk.Canvas(body, bg=BG, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.editor = tk.Frame(body, bg=PANEL, width=270, padx=16, pady=16)
        self.editor.pack(side="right", fill="y", padx=(12, 0))
        self.editor.pack_propagate(False)
        tk.Label(self.editor, text="СВОЙСТВА БЛОКА", fg=TEXT, bg=PANEL,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 16))
        tk.Label(self.editor, text="Название", fg="#aab5c5", bg=PANEL).pack(anchor="w")
        self.title_var = tk.StringVar()
        self.title_var.trace_add("write", self.update_title)
        title_entry = tk.Entry(self.editor, textvariable=self.title_var, bg="#10151e", fg=TEXT,
                               insertbackground=TEXT, relief="flat")
        title_entry.pack(fill="x", pady=(5, 14), ipady=7)
        title_entry.bind("<KeyPress>", self.remember_key)
        self.bind_history(title_entry)
        tk.Label(self.editor, text="Описание", fg="#aab5c5", bg=PANEL).pack(anchor="w")
        self.description = tk.Text(self.editor, height=7, wrap="word", bg="#10151e", fg=TEXT,
                                   insertbackground=TEXT, relief="flat", padx=8, pady=8)
        self.description.pack(fill="x", pady=(5, 14))
        self.description.bind("<KeyRelease>", self.update_description)
        self.description.bind("<KeyPress>", self.remember_key)
        self.bind_history(self.description)
        self.count_label = tk.Label(self.editor, text="Повторить раз", fg="#aab5c5", bg=PANEL)
        self.count_var = tk.StringVar(value="3")
        self.count_var.trace_add("write", self.update_count)
        self.count_input = tk.Spinbox(self.editor, from_=1, to=999, textvariable=self.count_var,
                                      bg="#10151e", fg=TEXT, insertbackground=TEXT, relief="flat")
        self.count_input.bind("<KeyPress>", self.remember_key)
        self.count_input.bind("<ButtonPress-1>", lambda _e: self.remember())
        self.bind_history(self.count_input)
        self.help = tk.Label(self.editor, text="Ctrl+Z — отменить · Ctrl+Y — повторить.",
                             fg="#78869a", bg=PANEL, wraplength=230, justify="left")
        self.help.pack(anchor="w", pady=(8, 0))

        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<Button-3>", self.right_click)
        self.canvas.bind("<B1-Motion>", self.move)
        self.canvas.bind("<B3-Motion>", self.move)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<ButtonRelease-3>", self.release)
        self.bind_history(self.canvas)
        root.bind("<Delete>", self.delete_selected)
        root.bind_all("<Control-z>", self.undo)
        root.bind_all("<Control-y>", self.redo)
        root.bind_all("<KeyPress>", self.history_shortcut, add="+")
        start = self.add_node("start", "Старт", 90, 210)
        action = self.add_node("action", "Действие", 370, 210)
        end = self.add_node("end", "Финиш", 650, 210)
        self.links = [(start, "next", action), (action, "next", end)]
        self.draw()

    def button(self, parent, label, command, color="#293344"):
        button = tk.Button(parent, text=label, command=command, bg=color, fg=TEXT,
                           activebackground="#3b4960", activeforeground=TEXT,
                           relief="flat", padx=10, pady=7)
        self.bind_history(button)
        return button

    def bind_history(self, widget):
        widget.bind("<Control-z>", self.undo)
        widget.bind("<Control-y>", self.redo)
        widget.bind("<KeyPress>", self.history_shortcut, add="+")

    def history_shortcut(self, event):
        if event.state & 0x4:
            key = event.keysym.lower()
            if event.keycode == 90 or key in ("z", "cyrillic_ya"): return self.undo(event)
            if event.keycode == 89 or key in ("y", "cyrillic_en"): return self.redo(event)

    def state(self):
        return {"nodes": copy.deepcopy(self.nodes), "links": copy.deepcopy(self.links),
                "bends": copy.deepcopy(self.bends), "anchors": copy.deepcopy(self.link_anchors), "seq": self.seq}

    def remember(self):
        state = self.state()
        if not self.undo_stack or self.undo_stack[-1] != state:
            self.undo_stack.append(state)
            del self.undo_stack[:-100]
        self.redo_stack.clear()

    def remember_key(self, event):
        key = event.keysym
        if event.state & 0x4:
            if event.keycode not in (86, 88) and key.lower() not in ("v", "x", "cyrillic_che", "cyrillic_em"): return
        elif key not in ("BackSpace", "Delete", "Return", "KP_Enter", "space") and not (event.char and event.char.isprintable()):
            return
        self.remember()

    def restore(self, state):
        self.nodes = copy.deepcopy(state["nodes"])
        self.links = copy.deepcopy(state["links"])
        self.bends = copy.deepcopy(state["bends"])
        self.link_anchors = copy.deepcopy(state["anchors"])
        self.seq = state["seq"]
        if self.selected not in self.nodes: self.select(None)
        else: self.select(self.selected)
        self.draw()

    def undo(self, _event=None):
        if self.undo_stack:
            self.redo_stack.append(self.state())
            self.restore(self.undo_stack.pop())
        return "break"

    def redo(self, _event=None):
        if self.redo_stack:
            self.undo_stack.append(self.state())
            self.restore(self.redo_stack.pop())
        return "break"

    def add_node(self, kind, title, x, y):
        self.seq += 1
        self.nodes[self.seq] = {"id": self.seq, "type": kind, "title": title,
                                "description": "", "count": 3, "rotation": 0, "x": x, "y": y}
        return self.seq

    def append_before_end(self, kind):
        self.remember()
        new_id = self.add_node(kind, "Цикл" if kind == "loop" else "Новое действие",
                               350 + (self.seq % 3) * 35, 120 + (self.seq % 5) * 55)
        end = next((i for i, n in self.nodes.items() if n["type"] == "end"), None)
        previous_link = next(((a, p) for a, p, b in self.links if b == end), None)
        if end is not None and previous_link:
            previous, previous_port = previous_link
            self.link_anchors.pop((previous, previous_port, end), None)
            self.links = [(a, p, b) for a, p, b in self.links if not (a == previous and b == end)]
            self.links.extend(((previous, previous_port, new_id), (new_id, "exit" if kind == "loop" else "next", end)))
        self.select(new_id)
        self.draw()

    def add_action(self): self.append_before_end("action")
    def add_loop(self): self.append_before_end("loop")

    def ports(self, node):
        incoming = None if node["type"] == "start" else self.transform(node, 0, 50 if node["type"] != "loop" else 58)
        if node["type"] == "end": local = {}
        elif node["type"] == "loop": local = {"body": (NODE_W, 40), "exit": (NODE_W, 82)}
        else: local = {"next": (NODE_W, 50)}
        outgoing = {p: self.transform(node, *point) for p, point in local.items()}
        return incoming, outgoing

    def node_at(self, x, y):
        for node in reversed(list(self.nodes.values())):
            lx, ly = self.untransform(node, x, y)
            if 0 <= lx <= NODE_W and 0 <= ly <= self.node_height(node): return node["id"]
        return None

    def edge_anchor(self, node_id, x, y):
        node = self.nodes[node_id]
        lx, ly = self.untransform(node, x, y)
        h = self.node_height(node)
        distances = [(abs(lx), (0, max(0, min(h, ly)))),
                     (abs(NODE_W-lx), (NODE_W, max(0, min(h, ly)))),
                     (abs(ly), (max(0, min(NODE_W, lx)), 0)),
                     (abs(h-ly), (max(0, min(NODE_W, lx)), h))]
        return min(distances, key=lambda item: item[0])[1]

    def link_ends(self, source, port, target):
        key = (source, port, target)
        _, outputs = self.ports(self.nodes[source])
        incoming, _ = self.ports(self.nodes[target])
        saved = self.link_anchors.get(key, {})
        start = self.transform(self.nodes[source], *saved["from"]) if saved.get("from") else outputs.get(port)
        end = self.transform(self.nodes[target], *saved["to"]) if saved.get("to") else incoming
        return start, end

    def node_height(self, node):
        return 112 if node["type"] == "loop" else 92

    def transform(self, node, x, y):
        h, angle = self.node_height(node), node.get("rotation", 0) % 360
        cx, cy = NODE_W / 2, h / 2
        dx, dy = x - cx, y - cy
        radians = math.radians(angle)
        dx, dy = dx * math.cos(radians) - dy * math.sin(radians), dx * math.sin(radians) + dy * math.cos(radians)
        return node["x"] + cx + dx, node["y"] + cy + dy

    def untransform(self, node, x, y):
        h, angle = self.node_height(node), math.radians(node.get("rotation", 0) % 360)
        cx, cy = NODE_W / 2, h / 2
        dx, dy = x - node["x"] - cx, y - node["y"] - cy
        dx, dy = dx * math.cos(angle) + dy * math.sin(angle), -dx * math.sin(angle) + dy * math.cos(angle)
        return cx + dx, cy + dy

    def rotation_handle(self, node):
        return self.transform(node, NODE_W / 2, -24)

    @staticmethod
    def connector_points(start, bends, end, steps=16):
        def cubic(p0, p1, c1, c2, t):
            u = 1 - t
            return (u**3*p0[0] + 3*u*u*t*c1[0] + 3*u*t*t*c2[0] + t**3*p1[0],
                    u**3*p0[1] + 3*u*u*t*c1[1] + 3*u*t*t*c2[1] + t**3*p1[1])
        anchors = [start, *bends, end]
        curve = []
        last_segment = len(anchors) - 2
        for i in range(len(anchors) - 1):
            p0, p1 = anchors[i], anchors[i+1]
            prev = anchors[i-1] if i else p0
            after = anchors[i+2] if i < last_segment else p1
            c1 = tuple(p0[j] + (p1[j]-p0[j])/(3 if i == 0 else 6) if i == 0
                       else p0[j] + (p1[j]-prev[j])/6 for j in (0, 1))
            c2 = tuple(p1[j] - (p1[j]-p0[j])/3 if i == last_segment
                       else p1[j] - (after[j]-p0[j])/6 for j in (0, 1))
            curve.extend(cubic(p0, p1, c1, c2, step/steps) for step in range(steps + (0 if i < last_segment else 1)))
        return curve

    def draw(self):
        c = self.canvas
        c.delete("all")
        w, h = max(c.winfo_width(), 650), max(c.winfo_height(), 450)
        for x in range(0, w, 24):
            for y in range(0, h, 24): c.create_oval(x, y, x+2, y+2, fill="#28303d", outline="")
        for source, port, target in self.links:
            if source in self.nodes and target in self.nodes:
                start, end = self.link_ends(source, port, target)
                if start and end:
                    key = (source, port, target)
                    bends = self.bends.get(key, [])
                    curve = self.connector_points(start, bends, end)
                    c.create_line(*[v for point in curve for v in point], fill="#62d6b1", width=3, arrow="last")
                    if key == self.selected_link:
                        for bend in bends:
                            c.create_polygon(bend[0], bend[1]-7, bend[0]+7, bend[1], bend[0], bend[1]+7, bend[0]-7, bend[1], fill="#f0b65a", outline=BG, width=2)
        if self.pending and self.mouse_pos:
            source = self.nodes[self.pending[0]]
            _, outs = self.ports(source)
            p = self.transform(source, *self.pending_anchor) if self.pending_anchor else outs.get(self.pending[1])
            if p: c.create_line(*p, *self.mouse_pos, fill="#62d6b1", width=2, dash=(5, 4), arrow="last")

        for node in self.nodes.values():
            x, y, kind = node["x"], node["y"], node["type"]
            height = self.node_height(node)
            color = {"start": "#287c64", "action": "#293344", "loop": "#705b32", "end": "#805348"}[kind]
            corners = [self.transform(node, 0, 0), self.transform(node, NODE_W, 0),
                       self.transform(node, NODE_W, height), self.transform(node, 0, height)]
            c.create_polygon(*[v for point in corners for v in point], fill=NODE,
                              outline="#55c5a2" if node["id"] == self.selected else "#354052", width=2)
            header = [self.transform(node, 0, 0), self.transform(node, NODE_W, 0),
                      self.transform(node, NODE_W, 34), self.transform(node, 0, 34)]
            c.create_polygon(*[v for point in header for v in point], fill=color, outline="")
            title_pos = self.transform(node, NODE_W/2, 17)
            c.create_text(*title_pos, text=node["title"], fill=TEXT, anchor="center", angle=-node.get("rotation", 0), font=("Segoe UI", 10, "bold"))
            summary = (f"{node.get('count', 3)} повтора" if kind == "loop" else
                       node.get("description", "") or {"start": "Начало цепочки", "action": "Добавьте описание", "end": "Конец цепочки"}[kind])
            summary_pos = self.transform(node, NODE_W/2, 76 if kind == "loop" else 60)
            c.create_text(*summary_pos, text=summary[:28], fill="#aab5c5", anchor="center", angle=-node.get("rotation", 0), font=("Segoe UI", 9))
            _, outputs = self.ports(node)
            for port, (px, py) in outputs.items():
                if kind == "loop": c.create_text(px-14, py, text="тело" if port == "body" else "выход", fill="#aab5c5", anchor="e", font=("Segoe UI", 8))
            if node["id"] == self.selected:
                top = self.transform(node, NODE_W/2, 0)
                handle = self.rotation_handle(node)
                c.create_line(*top, *handle, fill="#f0b65a", width=2, dash=(3, 3))
                c.create_oval(handle[0]-8, handle[1]-8, handle[0]+8, handle[1]+8,
                              fill="#f0b65a", outline=BG, width=2)
        c.create_text(14, h-16, text="ЛКМ: тяните от блока к блоку · Shift+ЛКМ: переместить блок · щелчок по линии: точка изгиба",
                      fill="#78869a", anchor="w", font=("Segoe UI", 9))

    def hit(self, x, y):
        for node in self.nodes.values():
            if node["id"] == self.selected:
                hx, hy = self.rotation_handle(node)
                if (hx-x)**2 + (hy-y)**2 < 225: return "rotate", node["id"]
        if self.selected_link:
            for index, (bx, by) in enumerate(self.bends.get(self.selected_link, [])):
                if (bx-x)**2 + (by-y)**2 < 225: return "bend", self.selected_link, index
        for node in reversed(list(self.nodes.values())):
            incoming, outputs = self.ports(node)
            for port, (px, py) in outputs.items():
                if (px-x)**2 + (py-y)**2 < 220: return "out", node["id"], port
            if incoming and (incoming[0]-x)**2 + (incoming[1]-y)**2 < 220: return "in", node["id"]
        for source, port, target in self.links:
            if source not in self.nodes or target not in self.nodes: continue
            start, end = self.link_ends(source, port, target)
            if not start or not end: continue
            key = (source, port, target)
            curve = self.connector_points(start, self.bends.get(key, []), end)
            if min(self.segment_distance(x, y, a, b) for a, b in zip(curve, curve[1:])) < 10:
                return "link", key
        for node in reversed(list(self.nodes.values())):
            lx, ly = self.untransform(node, x, y)
            if 0 <= lx <= NODE_W and 0 <= ly <= self.node_height(node): return "node", node["id"]
        return None

    @staticmethod
    def segment_distance(px, py, a, b):
        dx, dy = b[0]-a[0], b[1]-a[1]
        t = max(0, min(1, ((px-a[0])*dx + (py-a[1])*dy) / max(dx*dx + dy*dy, 1)))
        return ((px-a[0]-t*dx)**2 + (py-a[1]-t*dy)**2)**0.5

    def click(self, event):
        target = self.hit(event.x, event.y)
        if target and target[0] == "out":
            self.pending = (target[1], target[2]); self.pending_anchor = None
            self.left_connect = True
            self.mouse_pos = (event.x, event.y); self.draw(); return
        if target and target[0] == "in": self.connect(target[1]); self.draw(); return
        if target and target[0] == "link":
            self.selected_link = target[1]
            source, port, dest = target[1]
            start, end = self.link_ends(source, port, dest)
            points = self.bends.setdefault(target[1], [])
            curve = self.connector_points(start, points, end)
            segment = min(range(len(curve)), key=lambda i: self.segment_distance(event.x, event.y, curve[i], curve[min(i+1, len(curve)-1)]))
            insert_at = min(segment // 16, len(points))
            self.remember()
            points.insert(insert_at, [event.x, event.y])
            self.drag = ("bend", target[1], insert_at)
            self.select(None); self.draw(); return
        if target and target[0] == "bend":
            self.selected_link = target[1]
            self.remember()
            self.drag = ("bend", target[1], target[2])
            self.select(None); self.draw(); return
        if target and target[0] == "rotate":
            self.selected = target[1]
            self.remember()
            self.drag = ("rotate", target[1])
            self.draw(); return
        self.selected_link = None
        node_id = self.node_at(event.x, event.y)
        if node_id is not None and self.nodes[node_id]["type"] != "end":
            if event.state & 0x1:
                self.pending = self.pending_anchor = None
                self.left_connect = False
                self.select(node_id)
                self.remember()
                self.drag = (node_id, event.x, event.y)
            else:
                _, outputs = self.ports(self.nodes[node_id])
                port = "body" if "body" in outputs else next(iter(outputs), None)
                self.pending = (node_id, port)
                self.pending_anchor = self.edge_anchor(node_id, event.x, event.y)
                self.left_connect = True
                self.select(node_id)
                self.drag = None
        else:
            self.pending = self.pending_anchor = None
            self.left_connect = False
            self.select(node_id if target and target[0] == "node" else None)
            self.drag = None
        self.draw()

    def right_click(self, event):
        target = self.hit(event.x, event.y)
        source = self.node_at(event.x, event.y)
        if source in self.nodes:
            _, outputs = self.ports(self.nodes[source])
            port = (target[2] if target and target[0] == "out" and target[1] == source
                    else "body" if "body" in outputs else next(iter(outputs), None))
        else:
            port = None
        if source in self.nodes and port:
            self.pending = (source, port)
            self.pending_anchor = None if target and target[0] == "out" else self.edge_anchor(source, event.x, event.y)
            self.mouse_pos = (event.x, event.y)
            self.right_connect = True
            self.draw()
        return "break"

    def move(self, event):
        if self.pending: self.mouse_pos = (event.x, event.y); self.draw()
        if self.drag:
            if self.drag[0] == "bend":
                self.bends[self.drag[1]][self.drag[2]] = [event.x, event.y]
                self.draw(); return
            if self.drag[0] == "rotate":
                node = self.nodes[self.drag[1]]
                cx, cy = node["x"] + NODE_W/2, node["y"] + self.node_height(node)/2
                node["rotation"] = (math.degrees(math.atan2(event.y-cy, event.x-cx)) + 90) % 360
                self.draw(); return
            node = self.nodes[self.drag[0]]
            node["x"] += event.x-self.drag[1]; node["y"] += event.y-self.drag[2]
            self.drag = (node["id"], event.x, event.y); self.draw()

    def connect(self, target, target_anchor=None):
        if self.pending and self.pending[0] != target:
            source, port = self.pending
            if (source, port, target) in self.links:
                self.pending = None
                self.pending_anchor = None
                return
            self.remember()
            removed = [link for link in self.links if (link[0] == source and link[1] == port) or
                       (link[2] == target and self.nodes[target]["type"] != "loop")]
            self.links = [link for link in self.links if link not in removed]
            for a, p, b in removed:
                self.bends.pop((a, p, b), None)
                self.link_anchors.pop((a, p, b), None)
            key = (source, port, target)
            self.links.append(key)
            if self.pending_anchor or target_anchor:
                self.link_anchors[key] = {"from": self.pending_anchor, "to": target_anchor}
        self.pending = None
        self.pending_anchor = None

    def release(self, event):
        target = self.hit(event.x, event.y)
        if getattr(self, "right_connect", False):
            target_id = self.node_at(event.x, event.y)
            if target_id is not None and self.nodes[target_id]["type"] != "start":
                self.connect(target_id, self.edge_anchor(target_id, event.x, event.y))
            self.pending = None
            self.pending_anchor = None
            self.mouse_pos = None
            self.right_connect = False
        elif self.left_connect:
            target_id = self.node_at(event.x, event.y)
            if target_id is not None and self.nodes[target_id]["type"] != "start":
                self.connect(target_id, self.edge_anchor(target_id, event.x, event.y))
            else:
                self.pending = None
                self.pending_anchor = None
            self.mouse_pos = None
            self.left_connect = False
        elif target and target[0] == "in": self.connect(target[1])
        self.drag = None; self.draw()

    def select(self, node_id):
        self.selected = node_id
        self.loading = True
        node = self.nodes.get(node_id)
        self.title_var.set(node.get("title", "") if node else "")
        self.description.delete("1.0", "end")
        if node: self.description.insert("1.0", node.get("description", ""))
        self.count_var.set(str(node.get("count", 3)) if node and node["type"] == "loop" else "3")
        if node and node["type"] == "loop":
            self.count_label.pack(anchor="w")
            self.count_input.pack(fill="x", pady=(5, 0), ipady=5)
        else:
            self.count_label.pack_forget(); self.count_input.pack_forget()
        self.help.configure(text="Изменения сохраняются сразу. Ctrl+Z отменяет последнее. Потяните круглую ручку для поворота." if node else "Ctrl+Z — отменить · Ctrl+Y — повторить.")
        self.loading = False

    def update_title(self, *_):
        if not self.loading and self.selected in self.nodes:
            self.nodes[self.selected]["title"] = self.title_var.get()[:40]; self.draw()

    def update_description(self, _event=None):
        if not self.loading and self.selected in self.nodes:
            self.nodes[self.selected]["description"] = self.description.get("1.0", "end-1c")[:300]; self.draw()

    def update_count(self, *_):
        if not self.loading and self.selected in self.nodes and self.nodes[self.selected]["type"] == "loop":
            try: self.nodes[self.selected]["count"] = max(1, min(999, int(self.count_var.get())))
            except ValueError: return
            self.draw()

    def delete_selected(self, _event=None):
        if self.selected_link:
            key = self.selected_link
            if key in self.links:
                self.remember()
                self.links.remove(key)
                self.bends.pop(key, None)
                self.link_anchors.pop(key, None)
            self.selected_link = None
            self.draw()
            return "break"
        node_id = self.selected
        if node_id and self.nodes[node_id]["type"] in ("action", "loop"):
            self.remember()
            incoming = next(((a, p) for a, p, b in self.links if b == node_id), None)
            port = "exit" if self.nodes[node_id]["type"] == "loop" else "next"
            outgoing = next(((p, b) for a, p, b in self.links if a == node_id and p == port), None)
            self.nodes.pop(node_id)
            removed = [link for link in self.links if link[0] == node_id or link[2] == node_id]
            self.links = [link for link in self.links if link not in removed]
            for a, p, b in removed:
                self.bends.pop((a, p, b), None)
                self.link_anchors.pop((a, p, b), None)
            if incoming and outgoing: self.links.append((incoming[0], incoming[1], outgoing[1]))
            self.select(None); self.draw()

    def show_sequence(self):
        starts = [i for i, n in self.nodes.items() if n["type"] == "start"]
        if not starts: messagebox.showerror("Нет начала", "В схеме нет блока «Старт»."); return
        edges = {(a, port): b for a, port, b in self.links}

        def walk(current, stop=None):
            result, seen = [], set()
            while current is not None:
                if current == stop: return result, True
                if current in seen: raise ValueError("Обнаружен цикл без блока «Цикл».")
                seen.add(current)
                node = self.nodes.get(current)
                if not node: return result, False
                if node["type"] == "end": return result, stop is None
                if node["type"] == "action":
                    result.append(node["title"] + (f" — {node['description']}" if node.get("description") else ""))
                    current = edges.get((current, "next")); continue
                if node["type"] == "loop":
                    body, exit_to = edges.get((current, "body")), edges.get((current, "exit"))
                    if body is None or exit_to is None: raise ValueError(f"Подключите у цикла «{node['title']}» тело и выход.")
                    for _ in range(node.get("count", 3)):
                        part, returned = walk(body, current)
                        if not returned: raise ValueError(f"Соедините конец тела цикла «{node['title']}» обратно с ним.")
                        result.extend(part)
                        if len(result) > 150: raise ValueError("Цепочка длиннее 150 шагов. Уменьшите число повторов.")
                    current = exit_to; continue
                current = edges.get((current, "next"))
            return result, stop is None

        try:
            items, finished = walk(starts[0])
            if not finished: raise ValueError("Цепочка не доходит до блока «Финиш».")
            if len(items) > 150: raise ValueError("Цепочка длиннее 150 шагов. Уменьшите число повторов.")
            messagebox.showinfo("Последовательность действий", "\n".join(f"{i}. {text}" for i, text in enumerate(items, 1)) or "В цепочке пока нет действий.")
        except (ValueError, RecursionError) as error: messagebox.showwarning("Проверьте схему", str(error))

    def save(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("Последовательность", "*.json")])
        if path:
            with open(path, "w", encoding="utf-8") as file:
                bends = [{"source": a, "port": p, "target": b, "point": point}
                         for (a, p, b), point in self.bends.items()]
                anchors = [{"source": a, "port": p, "target": b, **points}
                           for (a, p, b), points in self.link_anchors.items()]
                json.dump({"nodes": list(self.nodes.values()), "links": self.links, "bends": bends, "anchors": anchors},
                          file, ensure_ascii=False, indent=2)

    def load(self):
        path = filedialog.askopenfilename(filetypes=[("Последовательность", "*.json")])
        if not path: return
        try:
            with open(path, encoding="utf-8") as file: data = json.load(file)
            nodes = {n["id"]: n for n in data["nodes"]}
            if any(n["type"] not in ("start", "action", "loop", "end") for n in nodes.values()): raise ValueError("Неизвестный тип блока")
            links = [tuple(link) if len(link) == 3 else (link[0], "next", link[1]) for link in data["links"]]
            self.nodes, self.links, self.seq = nodes, links, max(nodes, default=0)
            for node in nodes.values(): node.setdefault("rotation", 0)
            self.bends = {}
            for item in data.get("bends", []):
                points = item["point"]
                if points and isinstance(points[0], (int, float)): points = [points]
                self.bends[(item["source"], item["port"], item["target"])] = points
            self.link_anchors = {(item["source"], item["port"], item["target"]):
                                 {"from": item.get("from"), "to": item.get("to")}
                                 for item in data.get("anchors", [])}
            self.selected_link = None
            self.undo_stack.clear(); self.redo_stack.clear()
            self.select(None); self.draw()
        except (OSError, ValueError, KeyError, TypeError) as error:
            messagebox.showerror("Не удалось открыть файл", str(error))


if __name__ == "__main__":
    root = tk.Tk()
    SequenceEditor(root)
    root.mainloop()
