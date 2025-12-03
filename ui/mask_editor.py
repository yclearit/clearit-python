# ui/mask_editor.py
import cv2
import numpy as np
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk

class MaskEditor:
    def __init__(self, root, image_bgr, mask_uint8, score, callback):
        self.root = root
        self.root.title(f"Refine Tattoo Mask (Score: {score:.3f})")
        self.root.geometry("1200x900")
        self.root.configure(bg='#2b2b2b')

        self.original_image = image_bgr.copy()
        self.current_mask = mask_uint8.copy()  # 0 or 255
        self.callback = callback
        self.brush_size = 25
        self.tool_mode = "add"  # "add" or "remove"

        self.setup_ui()
        self.update_display()

    def setup_ui(self):
        # Top controls
        top = ttk.Frame(self.root, padding=10)
        top.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(top, text="Tool:", font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT, padx=5)
        self.tool_var = tk.StringVar(value="add")
        ttk.Radiobutton(top, text="Add", variable=self.tool_var, value="add", command=self.update_cursor).pack(side=tk.LEFT, padx=8)
        ttk.Radiobutton(top, text="Erase", variable=self.tool_var, value="remove", command=self.update_cursor).pack(side=tk.LEFT, padx=8)

        ttk.Label(top, text="Brush:", font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT, padx=(30,5))
        scale = ttk.Scale(top, from_=5, to=80, orient=tk.HORIZONTAL, command=self.update_brush)
        scale.set(self.brush_size)
        scale.pack(side=tk.LEFT, padx=5)
        self.brush_label = ttk.Label(top, text=f"{self.brush_size}px", foreground="white", background="#2b2b2b")
        self.brush_label.pack(side=tk.LEFT)

        btn_frame = ttk.Frame(top)
        btn_frame.pack(side=tk.RIGHT, padx=10)
        ttk.Button(btn_frame, text="Reset", command=self.reset_mask).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Clear All", command=self.clear_mask).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Save & Close", style="Accent.TButton", command=self.save_and_close).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="Cancel", command=self.root.quit).pack(side=tk.LEFT, padx=5)

        # Canvas
        canvas_frame = ttk.Frame(self.root)
        canvas_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)

        max_w, max_h = 1100, 700
        h, w = self.original_image.shape[:2]
        scale = min(max_w/w, max_h/h, 1.0)
        self.display_size = (int(w * scale), int(h * scale))
        self.scale_factor = scale

        self.canvas = tk.Canvas(canvas_frame, bg='#1e1e1e', highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.canvas.bind("<Button-1>", self.start_draw)
        self.canvas.bind("<B1-Motion>", self.draw)
        self.canvas.bind("<ButtonRelease-1>", lambda e: setattr(self, "drawing", False))

        self.drawing = False
        self.last_x = self.last_y = None

    def update_cursor(self):
        self.tool_mode = self.tool_var.get()
        self.canvas.config(cursor="circle" if self.tool_mode == "add" else "X_cursor")

    def update_brush(self, val):
        self.brush_size = int(float(val))
        self.brush_label.config(text=f"{self.brush_size}px")

    def start_draw(self, event):
        self.drawing = True
        self.last_x, self.last_y = self.canvas_to_img(event.x, event.y)
        self.draw_circle(self.last_x, self.last_y)

    def draw(self, event):
        if not self.drawing: return
        x, y = self.canvas_to_img(event.x, event.y)
        if self.last_x and self.last_y:
            self.draw_line(self.last_x, self.last_y, x, y)
        self.draw_circle(x, y)
        self.last_x, self.last_y = x, y
        self.update_display()

    def canvas_to_img(self, cx, cy):
        return int(cx / self.scale_factor), int(cy / self.scale_factor)

    def draw_circle(self, x, y):
        r = max(1, int(self.brush_size / self.scale_factor))
        value = 255 if self.tool_mode == "add" else 0
        cv2.circle(self.current_mask, (x, y), r, value, -1)

    def draw_line(self, x1, y1, x2, y2):
        r = max(1, int(self.brush_size / self.scale_factor))
        value = 255 if self.tool_mode == "add" else 0
        cv2.line(self.current_mask, (x1,y1), (x2,y2), value, r*2)

    def update_display(self):
        overlay = self.original_image.copy()
        mask_bin = (self.current_mask > 127).astype(np.uint8)
        color_overlay = np.zeros_like(overlay)
        color_overlay[:] = (60, 20, 220)  # Purple-red
        overlay = cv2.addWeighted(overlay, 0.6, color_overlay, 0.4, 0, dst=overlay, mask=mask_bin)

        disp = cv2.resize(overlay, self.display_size)
        disp_rgb = cv2.cvtColor(disp, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(disp_rgb)
        self.photo = ImageTk.PhotoImage(img)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo)

    def reset_mask(self):
        if messagebox.askyesno("Reset", "Reset to original model mask?"):
            # You'd pass original mask in constructor
            pass

    def clear_mask(self):
        if messagebox.askyesno("Clear", "Remove all mask pixels?"):
            self.current_mask[:] = 0
            self.update_display()

    def save_and_close(self):
        self.callback(self.current_mask.copy())
        self.root.quit()
        self.root.destroy()