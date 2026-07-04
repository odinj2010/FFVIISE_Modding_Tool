#!/usr/bin/env python3
import os
import sys
import shutil
import tempfile
from glob import glob
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(CURRENT_DIR)

try:
    from PyFF7.lgp import LGP, pack_lgp
    from PyFF7.tex import TEX
    from PyFF7.field import FieldFile
    from PyFF7.text import encode_text
    from PIL import Image, ImageTk
    from ff7.scene import Archive as SceneArchive, Scene as BattleScene
except ImportError as e:
    messagebox.showerror("Dependency Error", f"Failed to import required libraries. Make sure you run from the correct directory.\nError: {e}")
    sys.exit(1)

class FF7ModToolApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Antigravity Final Fantasy VII PC Modding Tool")
        self.root.geometry("1100x700")
        
        # Temp directory for extracted files
        self.temp_dir = os.path.join(CURRENT_DIR, "temp_extracted")
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
        os.makedirs(self.temp_dir, exist_ok=True)
        
        self.current_lgp_path = None
        self.current_lgp_name = None
        self.selected_file_in_lgp = None
        self.standalone_mode = False
        self.standalone_filepath = None
        self.scene_bin_mode = False
        self.kernel_bin_mode = False
        
        # Prepare list of items for ComboBoxes
        from PyFF7 import ITEM_DB
        self.item_list = []
        self.item_name_to_id = {}
        self.item_id_to_name = {}
        for (item_id, even_odd), name in ITEM_DB.items():
            if name.strip():
                self.item_list.append(name)
                self.item_name_to_id[name] = (item_id, even_odd)
                self.item_id_to_name[(item_id, even_odd)] = name
        self.item_list.sort()
        self.item_list.insert(0, "Empty Slot")
        self.item_name_to_id["Empty Slot"] = (0xFF, 1)
        self.item_id_to_name[(0xFF, 1)] = "Empty Slot"
        
        # Style configuration for dark mode
        self.style = ttk.Style()
        self.style.theme_use('clam')
        self.configure_styles()
        
        # Main Layout
        self.setup_ui()
        
    def create_backup(self, filepath):
        if filepath and os.path.exists(filepath):
            try:
                shutil.copy2(filepath, filepath + ".bak")
            except Exception as e:
                print(f"Warning: Backup failed: {e}")

    def scene_item_to_save_item(self, scene_item_id):
        if scene_item_id == 0xFFFF:
            return (0xFF, 1)  # Empty slot
        elif scene_item_id < 256:
            return (scene_item_id, 0)
        else:
            return (scene_item_id - 256, 1)

    def save_item_to_scene_item(self, item_id, even_odd):
        if item_id == 0xFF:
            return 0xFFFF
        if even_odd == 0:
            return item_id
        else:
            return 256 + item_id

    def configure_styles(self):
        # Dark Theme Palette
        self.bg_color = "#1e1e24"
        self.fg_color = "#e2e2e7"
        self.accent_color = "#4f46e5"
        self.accent_hover = "#6366f1"
        self.field_bg = "#2a2a35"
        
        self.root.configure(bg=self.bg_color)
        
        self.style.configure('.', background=self.bg_color, foreground=self.fg_color)
        self.style.configure('TFrame', background=self.bg_color)
        self.style.configure('TLabel', background=self.bg_color, foreground=self.fg_color, font=('Segoe UI', 10))
        self.style.configure('Header.TLabel', background=self.bg_color, foreground="#ffffff", font=('Segoe UI', 13, 'bold'))
        
        # Styled Buttons
        self.style.configure('TButton', background=self.accent_color, foreground="#ffffff", borderwidth=0, font=('Segoe UI', 10, 'bold'))
        self.style.map('TButton', background=[('active', self.accent_hover)])
        
        self.style.configure('Secondary.TButton', background="#3f3f46", foreground="#ffffff", borderwidth=0, font=('Segoe UI', 10))
        self.style.map('Secondary.TButton', background=[('active', '#52525b')])
        
        # Panedwindow & Treeview
        self.style.configure('TPanedwindow', background="#111115")
        self.style.configure('Treeview', background=self.field_bg, foreground=self.fg_color, fieldbackground=self.field_bg, rowheight=24)
        self.style.map('Treeview', background=[('selected', self.accent_color)], foreground=[('selected', '#ffffff')])
        
        # Combobox styling (both entry field and popdown listbox)
        self.style.configure('TCombobox', foreground='#000000', fieldbackground='#ffffff')
        self.style.map('TCombobox', foreground=[('readonly', '#000000')])
        
        self.root.option_add('*TCombobox*Listbox.background', '#ffffff')
        self.root.option_add('*TCombobox*Listbox.foreground', '#000000')
        self.root.option_add('*TCombobox*Listbox.selectBackground', self.accent_color)
        self.root.option_add('*TCombobox*Listbox.selectForeground', '#ffffff')
        
        # Notebook Tab styling
        self.style.configure('TNotebook.Tab', foreground='#000000', font=('Segoe UI', 10, 'bold'))
        self.style.map('TNotebook.Tab', 
                       foreground=[('selected', '#000000'), ('active', '#000000')])
        
    def setup_ui(self):
        # Top Control Bar
        top_bar = ttk.Frame(self.root, padding=10)
        top_bar.pack(fill=tk.X, side=tk.TOP)
        
        ttk.Label(top_bar, text="FF7 Modding Tool", style="Header.TLabel").pack(side=tk.LEFT, padx=5)
        
        self.open_lgp_btn = ttk.Button(top_bar, text="Open LGP Archive", command=self.choose_and_open_lgp)
        self.open_lgp_btn.pack(side=tk.LEFT, padx=10)
        
        self.open_standalone_btn = ttk.Button(top_bar, text="Open Standalone File", command=self.choose_and_open_standalone)
        self.open_standalone_btn.pack(side=tk.LEFT, padx=5)
        
        self.repack_btn = ttk.Button(top_bar, text="Repack & Save LGP", command=self.repack_lgp_archive, state=tk.DISABLED)
        self.repack_btn.pack(side=tk.LEFT, padx=5)
        
        self.extract_all_btn = ttk.Button(top_bar, text="Extract All Files", command=self.extract_all_files, state=tk.DISABLED)
        self.extract_all_btn.pack(side=tk.LEFT, padx=5)
        
        self.status_lbl = ttk.Label(top_bar, text="No archive loaded.")
        self.status_lbl.pack(side=tk.RIGHT, padx=10)
        
        # Paned Window Splitter
        self.paned = ttk.Panedwindow(self.root, orient=tk.HORIZONTAL)
        self.paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Left Panel: Archive Contents Tree
        left_frame = ttk.Frame(self.paned, padding=5)
        self.paned.add(left_frame, weight=1)
        
        ttk.Label(left_frame, text="Archive Files", font=('Segoe UI', 11, 'bold')).pack(anchor=tk.W, pady=5)
        
        tree_scroll = ttk.Scrollbar(left_frame)
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.file_tree = ttk.Treeview(left_frame, columns=("size", "type"), yscrollcommand=tree_scroll.set)
        self.file_tree.heading("#0", text="Filename", anchor=tk.W)
        self.file_tree.heading("size", text="Size (bytes)", anchor=tk.E)
        self.file_tree.heading("type", text="Type", anchor=tk.W)
        self.file_tree.column("#0", width=200, anchor=tk.W)
        self.file_tree.column("size", width=80, anchor=tk.E)
        self.file_tree.column("type", width=60, anchor=tk.W)
        self.file_tree.pack(fill=tk.BOTH, expand=True)
        self.file_tree.bind("<<TreeviewSelect>>", self.on_file_select)
        
        tree_scroll.config(command=self.file_tree.yview)
        
        # File Action Buttons below Tree
        actions_frame = ttk.Frame(left_frame, padding=5)
        actions_frame.pack(fill=tk.X, pady=5)
        
        self.extract_selected_btn = ttk.Button(actions_frame, text="Extract Selected File", command=self.extract_selected_file, style="Secondary.TButton", state=tk.DISABLED)
        self.extract_selected_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        
        self.replace_selected_btn = ttk.Button(actions_frame, text="Replace Raw File", command=self.replace_selected_file_raw, style="Secondary.TButton", state=tk.DISABLED)
        self.replace_selected_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        
        # Right Panel: Asset Previewer & Editor
        self.right_frame = ttk.Frame(self.paned, padding=5)
        self.paned.add(self.right_frame, weight=2)
        
        # Previewer placeholder view
        self.default_view = ttk.Frame(self.right_frame)
        self.default_view.pack(fill=tk.BOTH, expand=True)
        ttk.Label(self.default_view, text="Select a file from the list to view and edit contents.", anchor=tk.CENTER).pack(fill=tk.BOTH, expand=True)
        
        # Scene Editor View
        self.scene_editor_view = ttk.Frame(self.right_frame)
        
        ttk.Label(self.scene_editor_view, text="Battle Scene Enemy Stats Editor", font=('Segoe UI', 11, 'bold')).pack(anchor=tk.W, pady=5)
        
        # Notebook for three enemies
        self.scene_notebook = ttk.Notebook(self.scene_editor_view)
        self.scene_notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.enemy_tabs = []
        self.enemy_fields = []  # list of dicts holding Entry widgets for stats
        
        for i in range(3):
            tab = ttk.Frame(self.scene_notebook, padding=10)
            self.scene_notebook.add(tab, text=f"Enemy #{i+1}")
            self.enemy_tabs.append(tab)
            
            # Fields for stats
            fields = {}
            
            ttk.Label(tab, text="Name:").grid(row=0, column=0, sticky=tk.W, pady=5)
            name_lbl = ttk.Label(tab, text="Empty", font=('Segoe UI', 10, 'bold'))
            name_lbl.grid(row=0, column=1, sticky=tk.W, pady=5)
            fields["name"] = name_lbl
            
            stats_to_edit = [
                ("HP", "hp", 1, 0),
                ("MP", "mp", 1, 2),
                ("Level", "level", 2, 0),
                ("Speed", "speed", 2, 2),
                ("Luck", "luck", 3, 0),
                ("Evade", "evade", 3, 2),
                ("Strength", "strength", 4, 0),
                ("Defense", "defense", 4, 2),
                ("Magic", "magic", 5, 0),
                ("Magic Defense", "mdefense", 5, 2)
            ]
            
            for label_text, key, r, c in stats_to_edit:
                ttk.Label(tab, text=label_text + ":").grid(row=r, column=c, sticky=tk.W, padx=5, pady=5)
                entry = tk.Entry(tab, width=12, bg="#ffffff", fg="#000000", insertbackground="#000000")
                entry.grid(row=r, column=c+1, sticky=tk.W, padx=5, pady=5)
                fields[key] = entry
                
            # Add EXP, AP, Gil, and Morph Item
            ttk.Label(tab, text="EXP:").grid(row=6, column=0, sticky=tk.W, padx=5, pady=5)
            exp_entry = tk.Entry(tab, width=12, bg="#ffffff", fg="#000000", insertbackground="#000000")
            exp_entry.grid(row=6, column=1, sticky=tk.W, padx=5, pady=5)
            fields["exp"] = exp_entry
            
            ttk.Label(tab, text="AP:").grid(row=6, column=2, sticky=tk.W, padx=5, pady=5)
            ap_entry = tk.Entry(tab, width=12, bg="#ffffff", fg="#000000", insertbackground="#000000")
            ap_entry.grid(row=6, column=3, sticky=tk.W, padx=5, pady=5)
            fields["ap"] = ap_entry
            
            ttk.Label(tab, text="Gil:").grid(row=7, column=0, sticky=tk.W, padx=5, pady=5)
            gil_entry = tk.Entry(tab, width=12, bg="#ffffff", fg="#000000", insertbackground="#000000")
            gil_entry.grid(row=7, column=1, sticky=tk.W, padx=5, pady=5)
            fields["gil"] = gil_entry
            
            ttk.Label(tab, text="Morph Item:").grid(row=7, column=2, sticky=tk.W, padx=5, pady=5)
            morph_combo = ttk.Combobox(tab, values=self.item_list, width=15, state="readonly")
            morph_combo.grid(row=7, column=3, sticky=tk.W, padx=5, pady=5)
            fields["morph"] = morph_combo

            # Add Drops, Steals & Rates frame
            loot_frame = ttk.LabelFrame(tab, text="Drops, Steals & Rates (Loot)", padding=10)
            loot_frame.grid(row=8, column=0, columnspan=4, sticky=tk.W+tk.E, pady=10)
            
            loot_fields = []
            for j in range(4):
                ttk.Label(loot_frame, text=f"Slot {j+1}:").grid(row=j, column=0, sticky=tk.W, padx=5, pady=5)
                
                item_combo = ttk.Combobox(loot_frame, values=self.item_list, width=20, state="readonly")
                item_combo.grid(row=j, column=1, sticky=tk.W, padx=5, pady=5)
                
                type_combo = ttk.Combobox(loot_frame, values=["Drop", "Steal"], width=8, state="readonly")
                type_combo.grid(row=j, column=2, sticky=tk.W, padx=5, pady=5)
                type_combo.set("Drop")
                
                ttk.Label(loot_frame, text="Chance (0-63):").grid(row=j, column=3, sticky=tk.W, padx=5, pady=5)
                rate_entry = tk.Entry(loot_frame, width=5, bg="#ffffff", fg="#000000", insertbackground="#000000")
                rate_entry.grid(row=j, column=4, sticky=tk.W, padx=5, pady=5)
                
                loot_fields.append({
                    "item": item_combo,
                    "type": type_combo,
                    "rate": rate_entry
                })
            fields["loot"] = loot_fields
                
            self.enemy_fields.append(fields)
            
        scene_actions = ttk.Frame(self.scene_editor_view)
        scene_actions.pack(fill=tk.X, pady=10)
        
        ttk.Button(scene_actions, text="Save Changes to Scene", command=self.save_scene_stats_changes).pack(side=tk.RIGHT, padx=5)
        ttk.Button(scene_actions, text="Bulk Scale Stats...", command=self.show_bulk_scale_dialog).pack(side=tk.RIGHT, padx=5)
        
        # Texture Preview View
        self.texture_view = ttk.Frame(self.right_frame)
        self.tex_meta_lbl = ttk.Label(self.texture_view, text="Dimensions: - | Palettes: -", font=('Segoe UI', 10, 'italic'))
        self.tex_meta_lbl.pack(anchor=tk.W, padx=5, pady=2)
        
        self.img_label = tk.Label(self.texture_view, bg="#111115")
        self.img_label.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        tex_actions = ttk.Frame(self.texture_view)
        tex_actions.pack(fill=tk.X, pady=5)
        ttk.Button(tex_actions, text="Export to PNG", command=self.export_tex_to_png).pack(side=tk.LEFT, padx=5)
        ttk.Button(tex_actions, text="Replace Texture (PNG)", command=self.replace_tex_from_png).pack(side=tk.LEFT, padx=5)
        
        ttk.Label(tex_actions, text="Palette:").pack(side=tk.LEFT, padx=10)
        self.tex_palette_combo = ttk.Combobox(tex_actions, width=15, state="readonly")
        self.tex_palette_combo.pack(side=tk.LEFT, padx=5)
        self.tex_palette_combo.bind("<<ComboboxSelected>>", self.on_palette_change)
        
        # Field Dialog Editor View
        self.dialog_view = ttk.Frame(self.right_frame)
        ttk.Label(self.dialog_view, text="Field Dialog Text Editor", font=('Segoe UI', 11, 'bold')).pack(anchor=tk.W, pady=5)
        
        self.dialog_text_frame = ttk.Frame(self.dialog_view)
        self.dialog_text_frame.pack(fill=tk.BOTH, expand=True)
        
        self.dialog_scrollbar = ttk.Scrollbar(self.dialog_text_frame)
        self.dialog_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # We will dynamically populate a list of text entry boxes for strings or use a structured layout
        self.dialog_canvas = tk.Canvas(self.dialog_text_frame, bg=self.field_bg, highlightthickness=0, yscrollcommand=self.dialog_scrollbar.set)
        self.dialog_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.dialog_scrollbar.config(command=self.dialog_canvas.yview)
        
        self.dialog_inner_frame = ttk.Frame(self.dialog_canvas)
        self.dialog_canvas_window = self.dialog_canvas.create_window((0, 0), window=self.dialog_inner_frame, anchor=tk.NW)
        
        self.dialog_inner_frame.bind("<Configure>", lambda e: self.dialog_canvas.configure(scrollregion=self.dialog_canvas.bbox("all")))
        self.dialog_canvas.bind('<Configure>', lambda e: self.dialog_canvas.itemconfig(self.dialog_canvas_window, width=e.width))
        
        dialog_actions = ttk.Frame(self.dialog_view)
        dialog_actions.pack(fill=tk.X, pady=5)
        ttk.Button(dialog_actions, text="Save Changes to Dialog", command=self.save_dialog_changes).pack(side=tk.RIGHT, padx=5)
        
        # Materia AP Editor View
        self.materia_editor_view = ttk.Frame(self.right_frame)
        
        ttk.Label(self.materia_editor_view, text="Materia Data Editor", font=('Segoe UI', 11, 'bold')).pack(anchor=tk.W, pady=5)
        
        materia_content = ttk.Frame(self.materia_editor_view, padding=10)
        materia_content.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(materia_content, text="Select Materia:").grid(row=0, column=0, sticky=tk.W, pady=10)
        
        from PyFF7 import MATERIA_DB
        self.materia_names = []
        self.materia_id_to_name = {}
        self.materia_name_to_id = {}
        for i in range(96):
            name = MATERIA_DB.get(i, f"Unknown (0x{i:02x})")
            self.materia_names.append(f"{i:02d}: {name}")
            self.materia_name_to_id[f"{i:02d}: {name}"] = i
            self.materia_id_to_name[i] = f"{i:02d}: {name}"
            
        self.materia_combo = ttk.Combobox(materia_content, values=self.materia_names, width=30, state="readonly")
        self.materia_combo.grid(row=0, column=1, sticky=tk.W, padx=10, pady=10)
        self.materia_combo.bind("<<ComboboxSelected>>", self.on_materia_select)
        
        self.materia_ap_entries = []
        for level in range(2, 6):
            r = level - 1
            ttk.Label(materia_content, text=f"Level {level} AP Limit:").grid(row=r, column=0, sticky=tk.W, padx=5, pady=8)
            entry = tk.Entry(materia_content, width=15, bg="#ffffff", fg="#000000", insertbackground="#000000")
            entry.grid(row=r, column=1, sticky=tk.W, padx=10, pady=8)
            self.materia_ap_entries.append(entry)
            
        self.materia_info_lbl = ttk.Label(materia_content, text="Note: Level-up AP is stored divided by 100.\nEnter the exact total AP required (e.g. 10000).\nEnter N/A for unreachable levels.", justify=tk.LEFT)
        self.materia_info_lbl.grid(row=5, column=0, columnspan=2, sticky=tk.W, pady=15)
        
        # Columns 2 and 3 for Materia Properties
        ttk.Label(materia_content, text="Materia Type:").grid(row=1, column=2, sticky=tk.W, padx=15, pady=8)
        self.materia_type_combo = ttk.Combobox(materia_content, values=[
            "0: Independent (Default)", 
            "32: Independent (Stat Boost)", 
            "33: Independent (Pre-emptive)", 
            "48: Independent (Long Range)", 
            "52: Independent (Mega All)", 
            "64: Independent (EXP. Plus)", 
            "65: Independent (Gil/Enemy Plus)", 
            "25: Magic", 
            "59: Summon", 
            "22: Command (Steal/Sense)", 
            "18: Command (Slash-All/Double Cut)", 
            "51: Command (W-Magic/W-Summon)", 
            "37: Support (Counter/Absorb)", 
            "53: Support (All/Quadra)"
        ], width=25)
        self.materia_type_combo.grid(row=1, column=3, sticky=tk.W, padx=10, pady=8)
        
        ttk.Label(materia_content, text="Equip Effect ID:").grid(row=2, column=2, sticky=tk.W, padx=15, pady=8)
        self.materia_effect_entry = tk.Entry(materia_content, width=15, bg="#ffffff", fg="#000000", insertbackground="#000000")
        self.materia_effect_entry.grid(row=2, column=3, sticky=tk.W, padx=10, pady=8)
        
        ttk.Label(materia_content, text="Stat Modifier Type:").grid(row=3, column=2, sticky=tk.W, padx=15, pady=8)
        self.materia_mod_type_combo = ttk.Combobox(materia_content, values=["None", "Strength", "Vitality", "Magic", "Spirit", "Dexterity", "Luck", "HP %", "MP %"], width=20, state="readonly")
        self.materia_mod_type_combo.grid(row=3, column=3, sticky=tk.W, padx=10, pady=8)
        
        self.materia_level_mod_entries = []
        for lvl in range(1, 6):
            r = 3 + lvl
            ttk.Label(materia_content, text=f"Lvl {lvl} Modifier Value:").grid(row=r, column=2, sticky=tk.W, padx=15, pady=6)
            entry = tk.Entry(materia_content, width=15, bg="#ffffff", fg="#000000", insertbackground="#000000")
            entry.grid(row=r, column=3, sticky=tk.W, padx=10, pady=6)
            self.materia_level_mod_entries.append(entry)
        
        materia_actions = ttk.Frame(self.materia_editor_view)
        materia_actions.pack(fill=tk.X, pady=10)
        ttk.Button(materia_actions, text="Save Materia Changes", command=self.save_materia_ap_changes).pack(side=tk.RIGHT, padx=5)
        
        # Hex Editor View
        self.hex_editor_view = ttk.Frame(self.right_frame)
        ttk.Label(self.hex_editor_view, text="Raw Hex & Text Editor", font=('Segoe UI', 11, 'bold')).pack(anchor=tk.W, pady=5)
        
        # Hex Text Display Area
        hex_text_frame = ttk.Frame(self.hex_editor_view)
        hex_text_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        hex_scroll = ttk.Scrollbar(hex_text_frame)
        hex_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Using a monospaced font for hex alignment
        import tkinter.font as tkfont
        mono_font = tkfont.Font(family="Consolas", size=10)
        
        self.hex_text_area = tk.Text(hex_text_frame, wrap=tk.NONE, yscrollcommand=hex_scroll.set, bg=self.field_bg, fg=self.fg_color, font=mono_font, state=tk.DISABLED, insertbackground=self.fg_color)
        self.hex_text_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        hex_scroll.config(command=self.hex_text_area.yview)
        
        # Editing Controls Frame
        hex_edit_frame = ttk.LabelFrame(self.hex_editor_view, text="Edit Bytes", padding=10)
        hex_edit_frame.pack(fill=tk.X, pady=10)
        
        ttk.Label(hex_edit_frame, text="Offset (Hex, e.g. 0x1A or 1A):").grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)
        self.hex_offset_entry = tk.Entry(hex_edit_frame, width=15, bg="#ffffff", fg="#000000", insertbackground="#000000")
        self.hex_offset_entry.grid(row=0, column=1, sticky=tk.W, padx=5, pady=5)
        
        ttk.Label(hex_edit_frame, text="New Value(s) (Hex space-separated, e.g. FF 00 AA):").grid(row=0, column=2, sticky=tk.W, padx=5, pady=5)
        self.hex_value_entry = tk.Entry(hex_edit_frame, width=30, bg="#ffffff", fg="#000000", insertbackground="#000000")
        self.hex_value_entry.grid(row=0, column=3, sticky=tk.W, padx=5, pady=5)
        
        self.hex_apply_btn = ttk.Button(hex_edit_frame, text="Apply Changes (In-Memory)", command=self.apply_hex_changes)
        self.hex_apply_btn.grid(row=1, column=0, columnspan=4, sticky=tk.E, padx=5, pady=10)
        
        # Save controls
        hex_actions = ttk.Frame(self.hex_editor_view)
        hex_actions.pack(fill=tk.X, pady=5)
        ttk.Button(hex_actions, text="Save Hex Changes to File", command=self.save_hex_changes).pack(side=tk.RIGHT, padx=5)
        
        # Equipment & Items Editor View
        self.equipment_editor_view = ttk.Frame(self.right_frame)
        self.equip_title_lbl = ttk.Label(self.equipment_editor_view, text="Equipment Editor", font=('Segoe UI', 11, 'bold'))
        self.equip_title_lbl.pack(anchor=tk.W, pady=5)
        
        equip_select_frame = ttk.Frame(self.equipment_editor_view, padding=5)
        equip_select_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(equip_select_frame, text="Select Record:").pack(side=tk.LEFT, padx=5)
        self.equip_combo = ttk.Combobox(equip_select_frame, width=40, state="readonly")
        self.equip_combo.pack(side=tk.LEFT, padx=5)
        self.equip_combo.bind("<<ComboboxSelected>>", self.on_equip_record_select)
        
        self.show_raw_var = tk.BooleanVar(value=False)
        self.show_raw_chk = ttk.Checkbutton(equip_select_frame, text="Show Raw Bytes", variable=self.show_raw_var, command=lambda: self.on_equip_record_select(None))
        self.show_raw_chk.pack(side=tk.LEFT, padx=15)
        
        # Grid frame with Scrollbar for fields
        grid_container = ttk.Frame(self.equipment_editor_view)
        grid_container.pack(fill=tk.BOTH, expand=True, pady=5)
        
        grid_scroll = ttk.Scrollbar(grid_container)
        grid_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.equip_canvas = tk.Canvas(grid_container, bg=self.bg_color, highlightthickness=0, yscrollcommand=grid_scroll.set)
        self.equip_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        grid_scroll.config(command=self.equip_canvas.yview)
        
        self.equip_grid_frame = ttk.Frame(self.equip_canvas, padding=10)
        self.equip_canvas_window = self.equip_canvas.create_window((0, 0), window=self.equip_grid_frame, anchor=tk.NW)
        
        self.equip_grid_frame.bind("<Configure>", lambda e: self.equip_canvas.configure(scrollregion=self.equip_canvas.bbox("all")))
        self.equip_canvas.bind('<Configure>', lambda e: self.equip_canvas.itemconfig(self.equip_canvas_window, width=e.width))
        
        # Save button frame
        equip_actions = ttk.Frame(self.equipment_editor_view)
        equip_actions.pack(fill=tk.X, pady=10)
        ttk.Button(equip_actions, text="Save Record Changes", command=self.save_equip_changes).pack(side=tk.RIGHT, padx=5)
        
    def choose_and_open_lgp(self):
        file_path = filedialog.askopenfilename(
            title="Open FF7 LGP File",
            filetypes=[("LGP Files", "*.lgp"), ("All Files", "*.*")]
        )
        if not file_path:
            return
            
        self.open_lgp_file(file_path)
        
    def choose_and_open_standalone(self):
        file_path = filedialog.askopenfilename(
            title="Open Standalone Game File",
            filetypes=[
                ("Game Formats (.bin, .tex, .dat)", "*.bin;*.tex;*.dat"),
                ("Battle Scenes (scene.bin)", "*.bin"),
                ("Texture Files (.tex)", "*.tex"),
                ("Field/Data Files (.dat)", "*.dat"),
                ("All Files", "*.*")
            ]
        )
        if not file_path:
            return
            
        self.open_standalone_file(file_path)
        
    def open_standalone_file(self, file_path):
        self.root.config(cursor="wait")
        self.root.update()
        try:
            self.standalone_mode = True
            self.standalone_filepath = file_path
            self.current_lgp_path = None
            self.current_lgp_name = None
            base_name = os.path.basename(file_path)
            
            if base_name.lower() == "scene.bin":
                self.scene_bin_mode = True
                self.kernel_bin_mode = False
                with open(file_path, "rb") as f:
                    self.scene_archive = SceneArchive(f)
                
                # Populate Tree with scenes
                self.file_tree.delete(*self.file_tree.get_children())
                for idx in range(self.scene_archive.numScenes()):
                    scene = self.scene_archive.getScene(idx)
                    try:
                         enemy_names = [name for name in scene.getEnemyNames() if name.strip()]
                         enemy_names_str = ", ".join(enemy_names) if enemy_names else "Empty Encounter"
                    except:
                         enemy_names_str = "Unknown"
                    self.file_tree.insert("", tk.END, text=f"Scene #{idx:03d}", values=(enemy_names_str, ".bin"))
                
                self.status_lbl.config(text=f"Loaded Battle Scenes: {base_name}")
                self.repack_btn.config(state=tk.DISABLED)
                self.extract_all_btn.config(state=tk.DISABLED)
                self.show_view(self.default_view)
            elif base_name.lower() == "kernel.bin":
                self.scene_bin_mode = False
                self.kernel_bin_mode = True
                
                from ff7.kernel import Archive as KernelArchive
                with open(file_path, "rb") as f:
                    self.kernel_archive = KernelArchive(f)
                
                # Populate Tree with kernel files/sections
                self.file_tree.delete(*self.file_tree.get_children())
                
                kernel_sections = [
                    "Section #00: Commands",
                    "Section #01: Command groups",
                    "Section #02: Types of commands",
                    "Section #03: Attack data",
                    "Section #04: Usable items",
                    "Section #05: Weapons",
                    "Section #06: Armor",
                    "Section #07: Accessories",
                    "Section #08: Materia data",
                    "Section #09: Key items",
                    "Section #10: Magic data",
                    "Section #11: Summon data",
                    "Section #12: Enemy skill data",
                    "Section #13: Independent Materia data",
                    "Section #14: Support Materia data",
                    "Section #15: Magic Materia data",
                    "Section #16: Summon Materia data",
                    "Section #17: Battle commands description",
                    "Section #18: Limit break data",
                    "Section #19: Limit break description",
                    "Section #20: Character stats & growth",
                    "Section #21: Init data (character names/stats)",
                    "Section #22: Init media data (field assets)",
                    "Section #23: Level-up EXP limits",
                    "Section #24: Characters profiles description",
                    "Section #25: Battle commands names",
                    "Section #26: Battle commands description (alt)"
                ]
                
                for idx, file_obj in enumerate(self.kernel_archive.fileList):
                    name = kernel_sections[idx] if idx < len(kernel_sections) else f"Section #{idx:02d}"
                    size = file_obj.rawDataSize
                    self.file_tree.insert("", tk.END, text=name, values=(size, ".bin"))
                
                self.status_lbl.config(text=f"Loaded Kernel: {base_name}")
                self.repack_btn.config(state=tk.DISABLED)
                self.extract_all_btn.config(state=tk.DISABLED)
                self.show_view(self.default_view)
            else:
                self.scene_bin_mode = False
                self.kernel_bin_mode = False
                # Clean temp directory
                shutil.rmtree(self.temp_dir)
                os.makedirs(self.temp_dir, exist_ok=True)
                
                # Copy file to temp directory
                dest_path = os.path.join(self.temp_dir, base_name)
                shutil.copy2(file_path, dest_path)
                
                # Populate Tree with just this single file
                self.file_tree.delete(*self.file_tree.get_children())
                size = os.path.getsize(dest_path)
                ext = os.path.splitext(dest_path)[1].lower()
                
                item_id = self.file_tree.insert("", tk.END, text=base_name, values=(size, ext))
                self.file_tree.selection_set(item_id)
                
                self.status_lbl.config(text=f"Loaded Standalone: {base_name}")
                self.repack_btn.config(state=tk.DISABLED)
                self.extract_all_btn.config(state=tk.DISABLED)
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open standalone file: {e}")
        finally:
            self.root.config(cursor="")
            
    def open_lgp_file(self, file_path):
        self.root.config(cursor="wait")
        self.root.update()
        try:
            self.standalone_mode = False
            self.standalone_filepath = None
            self.scene_bin_mode = False
            self.current_lgp_path = file_path
            self.current_lgp_name = os.path.basename(file_path)
            
            # Clean temp directory
            shutil.rmtree(self.temp_dir)
            os.makedirs(self.temp_dir, exist_ok=True)
            
            # Unpack LGP to temp directory
            lgp = LGP(file_path)
            for e in lgp.load_files():
                filename = e[0]
                # Handles files inside folders in archives (rare but possible)
                dest_path = os.path.join(self.temp_dir, filename.replace('/', os.sep))
                os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                with open(dest_path, 'wb') as f:
                    f.write(e[1])
            
            # Populate Tree
            self.file_tree.delete(*self.file_tree.get_children())
            all_files = sorted(glob(os.path.join(self.temp_dir, "**"), recursive=True))
            for f in all_files:
                if os.path.isdir(f):
                    continue
                rel_path = os.path.relpath(f, self.temp_dir).replace(os.sep, '/')
                size = os.path.getsize(f)
                ext = os.path.splitext(f)[1].lower()
                self.file_tree.insert("", tk.END, text=rel_path, values=(size, ext))
                
            self.status_lbl.config(text=f"Loaded: {self.current_lgp_name}")
            self.repack_btn.config(state=tk.NORMAL)
            self.extract_all_btn.config(state=tk.NORMAL)
            self.show_view(self.default_view)
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open LGP file: {e}")
        finally:
            self.root.config(cursor="")
            
    def show_view(self, view_frame):
        self.default_view.pack_forget()
        self.texture_view.pack_forget()
        self.dialog_view.pack_forget()
        self.scene_editor_view.pack_forget()
        if hasattr(self, 'materia_editor_view'):
            self.materia_editor_view.pack_forget()
        if hasattr(self, 'hex_editor_view'):
            self.hex_editor_view.pack_forget()
        if hasattr(self, 'equipment_editor_view'):
            self.equipment_editor_view.pack_forget()
        view_frame.pack(fill=tk.BOTH, expand=True)
        
    def on_file_select(self, event):
        selected_items = self.file_tree.selection()
        if not selected_items:
            self.extract_selected_btn.config(state=tk.DISABLED)
            self.replace_selected_btn.config(state=tk.DISABLED)
            return
            
        self.selected_file_in_lgp = self.file_tree.item(selected_items[0])["text"]
        
        if hasattr(self, 'scene_bin_mode') and self.scene_bin_mode:
            self.extract_selected_btn.config(state=tk.DISABLED)
            self.replace_selected_btn.config(state=tk.DISABLED)
            if self.selected_file_in_lgp.startswith("Scene #"):
                scene_idx = int(self.selected_file_in_lgp.split("#")[1])
                self.load_battle_scene_editor(scene_idx)
            return
            
        if hasattr(self, 'kernel_bin_mode') and self.kernel_bin_mode:
            self.extract_selected_btn.config(state=tk.DISABLED)
            self.replace_selected_btn.config(state=tk.DISABLED)
            if self.selected_file_in_lgp.startswith("Section #"):
                try:
                    sec_idx = int(self.selected_file_in_lgp.split("#")[1].split(":")[0])
                    if sec_idx == 8:
                        self.load_materia_ap_editor()
                    elif sec_idx in [4, 5, 6, 7]:
                        self.load_equipment_editor(sec_idx)
                    else:
                        self.load_kernel_section_hex_editor(sec_idx)
                except Exception as e:
                    self.show_view(self.default_view)
            return
            
        self.extract_selected_btn.config(state=tk.NORMAL)
        self.replace_selected_btn.config(state=tk.NORMAL)
        
        file_path = os.path.join(self.temp_dir, self.selected_file_in_lgp.replace('/', os.sep))
        ext = os.path.splitext(file_path)[1].lower()
        
        if ext == ".tex":
            self.load_texture_preview(file_path)
        else:
            # Try parsing as field dialogue script first (handles extensionless files in flevel.lgp)
            try:
                from PyFF7.field import FieldFile
                test_ff = FieldFile(file_path)
                if hasattr(test_ff, 'field_script') and test_ff.field_script is not None:
                    self.load_field_dialog_editor(file_path)
                    return
            except Exception:
                pass
                
            if ext == ".dat":
                self.load_field_dialog_editor(file_path)
            else:
                self.load_file_hex_editor(file_path)
            
    def load_texture_preview(self, file_path):
        try:
            self.current_tex_obj = TEX(file_path)
            images = self.current_tex_obj.get_images()
            if not images:
                raise ValueError("No images found in TEX file")
            
            # Update metadata
            w, h = images[0].size
            num_pals = len(images)
            self.tex_meta_lbl.config(text=f"Dimensions: {w}x{h} | Palettes: {num_pals}")
            
            # Setup palette selector values
            pals_list = [f"Palette {i}" for i in range(num_pals)]
            self.tex_palette_combo.config(values=pals_list)
            self.tex_palette_combo.current(0)
            
            # Display first image
            self.update_tex_display(0)
            self.show_view(self.texture_view)
        except Exception as e:
            self.show_view(self.default_view)
            messagebox.showwarning("Warning", f"Could not preview texture: {e}")
            
    def on_palette_change(self, event):
        if not hasattr(self, 'current_tex_obj'):
            return
        idx = self.tex_palette_combo.current()
        if idx >= 0:
            self.update_tex_display(idx)
            
    def update_tex_display(self, idx):
        try:
            images = self.current_tex_obj.get_images()
            if not images or idx >= len(images):
                return
            img = images[idx]
            
            # Scale image for preview
            w, h = img.size
            max_w, max_h = 600, 400
            scale = min(max_w/w, max_h/h)
            if scale < 1.0 or scale > 2.0:
                new_size = (int(w*scale), int(h*scale))
                img_resized = img.resize(new_size, Image.Resampling.NEAREST)
            else:
                img_resized = img
                
            self.preview_image = ImageTk.PhotoImage(img_resized)
            self.img_label.config(image=self.preview_image)
        except Exception as e:
            pass
            
    def export_tex_to_png(self):
        if not self.selected_file_in_lgp:
            return
        file_path = os.path.join(self.temp_dir, self.selected_file_in_lgp.replace('/', os.sep))
        out_path = filedialog.asksaveasfilename(
            title="Export Texture as PNG",
            defaultextension=".png",
            filetypes=[("PNG Images", "*.png")]
        )
        if not out_path:
            return
            
        try:
            tex = TEX(file_path)
            images = tex.get_images()
            images[0].save(out_path)
            messagebox.showinfo("Export Successful", f"Saved texture as PNG: {out_path}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export texture: {e}")
            
    def replace_tex_from_png(self):
        if not self.selected_file_in_lgp:
            return
        file_path = os.path.join(self.temp_dir, self.selected_file_in_lgp.replace('/', os.sep))
        png_path = filedialog.askopenfilename(
            title="Choose PNG to replace texture",
            filetypes=[("PNG Images", "*.png")]
        )
        if not png_path:
            return
            
        try:
            img = Image.open(png_path)
            tex = TEX(img)
            # Rebuild TEX bytes (non-BMP mode is default for FF7 compatibility)
            data = tex.get_bytes(bmp_mode=False)
            with open(file_path, 'wb') as f:
                f.write(data)
                
            # Refresh preview
            self.load_texture_preview(file_path)
            
            if self.standalone_mode:
                self.create_backup(self.standalone_filepath)
                with open(self.standalone_filepath, 'wb') as f:
                    f.write(data)
                messagebox.showinfo("Success", f"Texture replaced successfully (backup created) in standalone file:\n{self.standalone_filepath}")
            else:
                messagebox.showinfo("Success", "Texture replaced successfully in temp files. Repack LGP to save changes.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to replace texture: {e}")
            
    def load_field_dialog_editor(self, file_path):
        # Clear dialog boxes
        for widget in self.dialog_inner_frame.winfo_children():
            widget.destroy()
            
        try:
            self.current_field_file = FieldFile(file_path)
            self.dialog_entries = []
            
            strings = self.current_field_file.field_script.get_strings()
            
            if not strings:
                ttk.Label(self.dialog_inner_frame, text="No editabe text strings found in this field file.").pack(pady=10)
                self.show_view(self.dialog_view)
                return
                
            for idx, string in enumerate(strings):
                row_frame = ttk.Frame(self.dialog_inner_frame, padding=5)
                row_frame.pack(fill=tk.X, expand=True)
                
                ttk.Label(row_frame, text=f"String #{idx}:", width=12).pack(side=tk.LEFT)
                
                # Multi-line entry for convenient dialogue editing
                entry = tk.Text(row_frame, height=2, wrap=tk.WORD, bg="#ffffff", fg="#000000", insertbackground="#000000")
                entry.insert(tk.END, string)
                entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
                
                self.dialog_entries.append(entry)
                
            self.show_view(self.dialog_view)
        except Exception as e:
            # Clean dialogue inner frame and show a friendly note in the editor view itself
            for widget in self.dialog_inner_frame.winfo_children():
                widget.destroy()
            
            label_text = (
                f"Note: This file ({os.path.basename(file_path)}) is a binary data file,\n"
                "but does not appear to be a standard Field Dialogue Script (.dat).\n\n"
                "The Dialogue Text Editor is only available for Field script files.\n"
                "However, you can still extract or replace this file using the\n"
                "action buttons below the file list on the left."
            )
            ttk.Label(self.dialog_inner_frame, text=label_text, justify=tk.LEFT, padding=20).pack(fill=tk.BOTH, expand=True)
            self.show_view(self.dialog_view)
            self.status_lbl.config(text=f"Loaded generic data: {os.path.basename(file_path)}")
            
    def save_dialog_changes(self):
        if not self.selected_file_in_lgp or not hasattr(self, 'current_field_file'):
            return
        
        file_path = os.path.join(self.temp_dir, self.selected_file_in_lgp.replace('/', os.sep))
        
        try:
            # Re-encode texts
            new_string_data = []
            for entry in self.dialog_entries:
                text_val = entry.get("1.0", tk.END).rstrip("\r\n")
                encoded = encode_text(text_val, field=True, JP=False)
                new_string_data.append(encoded)
                
            self.current_field_file.field_script.string_data = new_string_data
            
            # Save FieldFile back to temp directory
            # Field Files are always LZSS-compressed
            data = self.current_field_file.get_bytes(lzss_compress=True)
            with open(file_path, 'wb') as f:
                f.write(data)
                
            if self.standalone_mode:
                self.create_backup(self.standalone_filepath)
                with open(self.standalone_filepath, 'wb') as f:
                    f.write(data)
                messagebox.showinfo("Success", f"Dialog changes saved successfully (backup created) to standalone file:\n{self.standalone_filepath}")
            else:
                messagebox.showinfo("Success", "Dialog changes saved to temporary files. Repack LGP to save changes.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save dialog changes: {e}")
            
    def load_battle_scene_editor(self, scene_index):
        self.selected_scene_index = scene_index
        try:
            scene = self.scene_archive.getScene(scene_index)
            enemy_names = scene.getEnemyNames()
            
            import struct
            for i in range(3):
                fields = self.enemy_fields[i]
                tab_text = enemy_names[i].strip() if enemy_names[i].strip() else f"Enemy #{i+1} (Empty)"
                self.scene_notebook.tab(i, text=tab_text)
                
                offset = scene.enemyDataOffset + i * scene.enemyDataSize
                data = scene.data
                
                is_empty = not enemy_names[i].strip()
                
                fields["name"].config(text=tab_text)
                
                if not is_empty:
                    level = data[offset + scene.maxStringSize]
                    speed = data[offset + scene.maxStringSize + 1]
                    luck = data[offset + scene.maxStringSize + 2]
                    evade = data[offset + scene.maxStringSize + 3]
                    strength = data[offset + scene.maxStringSize + 4]
                    defense = data[offset + scene.maxStringSize + 5]
                    magic = data[offset + scene.maxStringSize + 6]
                    mdefense = data[offset + scene.maxStringSize + 7]
                    
                    mp = struct.unpack_from("<H", data, offset + scene.maxStringSize + 0x7C)[0]
                    ap = struct.unpack_from("<H", data, offset + scene.maxStringSize + 0x7E)[0]
                    morph_id = struct.unpack_from("<H", data, offset + scene.maxStringSize + 0x80)[0]
                    hp = struct.unpack_from("<I", data, offset + scene.maxStringSize + 0x84)[0]
                    exp = struct.unpack_from("<I", data, offset + scene.maxStringSize + 0x88)[0]
                    gil = struct.unpack_from("<I", data, offset + scene.maxStringSize + 0x8C)[0]
                else:
                    level = speed = luck = evade = strength = defense = magic = mdefense = mp = hp = 0
                    ap = exp = gil = 0
                    morph_id = 0xFFFF
                
                for key, val in [("level", level), ("speed", speed), ("luck", luck), ("evade", evade),
                                 ("strength", strength), ("defense", defense), ("magic", magic),
                                 ("mdefense", mdefense), ("mp", mp), ("hp", hp),
                                 ("exp", exp), ("ap", ap), ("gil", gil)]:
                    fields[key].config(state=tk.NORMAL)
                    fields[key].delete(0, tk.END)
                    fields[key].insert(0, str(val))
                    if is_empty:
                        fields[key].config(state=tk.DISABLED)
                
                fields["morph"].config(state="readonly" if not is_empty else tk.DISABLED)
                morph_name = self.item_id_to_name.get(self.scene_item_to_save_item(morph_id), "Empty Slot")
                fields["morph"].set(morph_name)
                
                # Load Drops & Steals
                rates_offset = offset + scene.maxStringSize + 0x68
                items_offset = offset + scene.maxStringSize + 0x6C
                
                rates = data[rates_offset:rates_offset+4] if not is_empty else [0]*4
                items = struct.unpack_from("<4H", data, items_offset) if not is_empty else [0xFFFF]*4
                
                for j in range(4):
                    loot_fields = fields["loot"][j]
                    
                    loot_fields["item"].config(state="readonly" if not is_empty else tk.DISABLED)
                    loot_fields["type"].config(state="readonly" if not is_empty else tk.DISABLED)
                    loot_fields["rate"].config(state=tk.NORMAL if not is_empty else tk.DISABLED)
                    
                    item_id = items[j]
                    rate = rates[j]
                    
                    item_name = self.item_id_to_name.get(self.scene_item_to_save_item(item_id), "Empty Slot")
                    loot_fields["item"].set(item_name)
                    
                    if rate < 0x80:
                        loot_fields["type"].set("Drop")
                        rate_val = rate
                    else:
                        loot_fields["type"].set("Steal")
                        rate_val = rate - 128
                        
                    loot_fields["rate"].delete(0, tk.END)
                    if not is_empty:
                        loot_fields["rate"].insert(0, str(rate_val))
                    else:
                        loot_fields["rate"].insert(0, "0")
                        
            self.show_view(self.scene_editor_view)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load scene data: {e}")
            
    def save_scene_stats_changes(self):
        if not hasattr(self, 'selected_scene_index') or not hasattr(self, 'scene_archive'):
            return
            
        try:
            scene_index = self.selected_scene_index
            scene = self.scene_archive.getScene(scene_index)
            data_array = bytearray(scene.data)
            
            import struct
            for i in range(3):
                fields = self.enemy_fields[i]
                offset = scene.enemyDataOffset + i * scene.enemyDataSize
                
                if fields["hp"].cget("state") == "disabled" or fields["hp"].cget("state") == tk.DISABLED:
                    continue
                    
                try:
                    hp = int(fields["hp"].get())
                    mp = int(fields["mp"].get())
                    level = int(fields["level"].get())
                    speed = int(fields["speed"].get())
                    luck = int(fields["luck"].get())
                    evade = int(fields["evade"].get())
                    strength = int(fields["strength"].get())
                    defense = int(fields["defense"].get())
                    magic = int(fields["magic"].get())
                    mdefense = int(fields["mdefense"].get())
                    
                    exp = int(fields["exp"].get())
                    ap = int(fields["ap"].get())
                    gil = int(fields["gil"].get())
                except ValueError:
                    messagebox.showerror("Error", "All stats must be valid integers.")
                    return
                
                morph_name = fields["morph"].get()
                morph_save_id = self.item_name_to_id.get(morph_name, (0xFF, 1))
                morph_id = self.save_item_to_scene_item(morph_save_id[0], morph_save_id[1])
                
                rates_list = []
                items_list = []
                for j in range(4):
                    loot_fields = fields["loot"][j]
                    item_name = loot_fields["item"].get()
                    item_save_id = self.item_name_to_id.get(item_name, (0xFF, 1))
                    item_id = self.save_item_to_scene_item(item_save_id[0], item_save_id[1])
                    
                    loot_type = loot_fields["type"].get()
                    try:
                        rate_val = int(loot_fields["rate"].get())
                    except ValueError:
                        rate_val = 0
                        
                    # Clamp rate_val to 0-63
                    rate_val = min(max(rate_val, 0), 63)
                    
                    if item_id == 0xFFFF:
                        rate_byte = 0
                    else:
                        if loot_type == "Drop":
                            rate_byte = rate_val
                        else:
                            rate_byte = rate_val + 128
                            
                    rates_list.append(rate_byte)
                    items_list.append(item_id)
                
                struct.pack_into("<B", data_array, offset + scene.maxStringSize, level)
                struct.pack_into("<B", data_array, offset + scene.maxStringSize + 1, speed)
                struct.pack_into("<B", data_array, offset + scene.maxStringSize + 2, luck)
                struct.pack_into("<B", data_array, offset + scene.maxStringSize + 3, evade)
                struct.pack_into("<B", data_array, offset + scene.maxStringSize + 4, strength)
                struct.pack_into("<B", data_array, offset + scene.maxStringSize + 5, defense)
                struct.pack_into("<B", data_array, offset + scene.maxStringSize + 6, magic)
                struct.pack_into("<B", data_array, offset + scene.maxStringSize + 7, mdefense)
                
                # Pack new spoils/drop stats
                # Rates: 4 bytes at rates_offset
                rates_offset = offset + scene.maxStringSize + 0x68
                for j in range(4):
                    data_array[rates_offset + j] = rates_list[j]
                    
                # Item IDs: 4 x WORD (8 bytes) at items_offset
                items_offset = offset + scene.maxStringSize + 0x6C
                struct.pack_into("<4H", data_array, items_offset, *items_list)
                
                # MP: 2 bytes
                struct.pack_into("<H", data_array, offset + scene.maxStringSize + 0x7C, mp)
                
                # AP: 2 bytes
                struct.pack_into("<H", data_array, offset + scene.maxStringSize + 0x7E, ap)
                
                # Morph: 2 bytes
                struct.pack_into("<H", data_array, offset + scene.maxStringSize + 0x80, morph_id)
                
                # HP: 4 bytes
                struct.pack_into("<I", data_array, offset + scene.maxStringSize + 0x84, hp)
                
                # EXP: 4 bytes
                struct.pack_into("<I", data_array, offset + scene.maxStringSize + 0x88, exp)
                
                # Gil: 4 bytes
                struct.pack_into("<I", data_array, offset + scene.maxStringSize + 0x8C, gil)
                
            scene.data = bytes(data_array)
            self.scene_archive.setScene(scene_index, scene)
            
            self.create_backup(self.standalone_filepath)
            with open(self.standalone_filepath, "wb") as f:
                self.scene_archive.writeToFile(f)
                
            selected_items = self.file_tree.selection()
            if selected_items:
                enemy_names = scene.getEnemyNames()
                enemy_names_str = ", ".join([name for name in enemy_names if name.strip()])
                self.file_tree.item(selected_items[0], values=(enemy_names_str, ".bin"))
                
            messagebox.showinfo("Success", f"Scene statistics successfully saved (backup created) to:\n{self.standalone_filepath}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save scene changes: {e}")
            
    def extract_selected_file(self):
        if not self.selected_file_in_lgp:
            return
        src_path = os.path.join(self.temp_dir, self.selected_file_in_lgp.replace('/', os.sep))
        dest_path = filedialog.asksaveasfilename(
            title="Extract File As",
            initialfile=os.path.basename(self.selected_file_in_lgp)
        )
        if not dest_path:
            return
        try:
            shutil.copy2(src_path, dest_path)
            messagebox.showinfo("Success", f"File extracted to: {dest_path}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to extract file: {e}")
            
    def replace_selected_file_raw(self):
        if not self.selected_file_in_lgp:
            return
        dest_path = os.path.join(self.temp_dir, self.selected_file_in_lgp.replace('/', os.sep))
        src_path = filedialog.askopenfilename(title="Select Raw File to Replace")
        if not src_path:
            return
        try:
            shutil.copy2(src_path, dest_path)
            # Update size in Tree
            selected_items = self.file_tree.selection()
            if selected_items:
                size = os.path.getsize(dest_path)
                ext = os.path.splitext(dest_path)[1].lower()
                self.file_tree.item(selected_items[0], values=(size, ext))
            
            # Reload preview
            self.on_file_select(None)
            
            if self.standalone_mode:
                self.create_backup(self.standalone_filepath)
                shutil.copy2(src_path, self.standalone_filepath)
                messagebox.showinfo("Success", f"File replaced successfully (backup created) in standalone file:\n{self.standalone_filepath}")
            else:
                messagebox.showinfo("Success", "Raw file replaced successfully. Repack LGP to save changes.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to replace raw file: {e}")
            
    def repack_lgp_archive(self):
        if not self.current_lgp_path:
            return
            
        out_path = filedialog.asksaveasfilename(
            title="Save Repacked LGP Archive",
            initialfile=self.current_lgp_name,
            filetypes=[("LGP Files", "*.lgp")]
        )
        if not out_path:
            return
            
        self.root.config(cursor="wait")
        self.root.update()
        try:
            # Build list of filenames and their source path on disk
            # In order to match PyFF7 pack_lgp interface:
            # filenames is a list of (arcname, diskpath) tuples
            # sorted alphabetically by filename stem
            files_to_pack = []
            for root, dirs, files in os.walk(self.temp_dir):
                for f in files:
                    disk_path = os.path.join(root, f)
                    arc_name = os.path.relpath(disk_path, self.temp_dir).replace(os.sep, '/')
                    files_to_pack.append((arc_name, disk_path))
                    
            files_to_pack.sort(key=lambda x: x[0].split('/')[-1].lower())
            
            self.create_backup(out_path)
            pack_lgp(files_to_pack, out_path)
            messagebox.showinfo("Success", f"Archive successfully repacked (backup created if overwritten) to:\n{out_path}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to repack LGP: {e}")
        finally:
            self.root.config(cursor="")
            
    def extract_all_files(self):
        if not self.current_lgp_path or not os.path.exists(self.temp_dir):
            return
            
        dest_dir = filedialog.askdirectory(title="Select Directory to Extract All Files")
        if not dest_dir:
            return
            
        self.root.config(cursor="wait")
        self.root.update()
        try:
            count = 0
            for root, dirs, files in os.walk(self.temp_dir):
                for file in files:
                    src_file = os.path.join(root, file)
                    rel_path = os.path.relpath(src_file, self.temp_dir)
                    dest_file = os.path.join(dest_dir, rel_path)
                    os.makedirs(os.path.dirname(dest_file), exist_ok=True)
                    shutil.copy2(src_file, dest_file)
                    count += 1
                    
            messagebox.showinfo("Success", f"Successfully extracted {count} files to:\n{dest_dir}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to extract all files: {e}")
        finally:
            self.root.config(cursor="")
            
    def show_bulk_scale_dialog(self):
        if not hasattr(self, 'scene_archive') or not self.scene_bin_mode:
            messagebox.showerror("Error", "You must open a scene.bin archive first to scale enemy stats.")
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("Bulk Scale Enemy Stats")
        dialog.geometry("450x520")
        dialog.configure(bg=self.bg_color)
        dialog.transient(self.root)
        dialog.grab_set()

        ttk.Label(dialog, text="Bulk Scale Enemy Stats", font=('Segoe UI', 12, 'bold')).pack(pady=10)
        
        info_text = "Multiply stats for all enemies across all 256 scenes.\nStats with a value of 0 will not be modified.\nDefault is 1.0 (no change)."
        ttk.Label(dialog, text=info_text, justify=tk.CENTER).pack(pady=5)

        form_frame = ttk.Frame(dialog, padding=10)
        form_frame.pack(fill=tk.BOTH, expand=True)

        stats_keys = [
            ("HP Multiplier", "hp"),
            ("MP Multiplier", "mp"),
            ("Level Multiplier", "level"),
            ("Speed Multiplier", "speed"),
            ("Luck Multiplier", "luck"),
            ("Evade Multiplier", "evade"),
            ("Strength Multiplier", "strength"),
            ("Defense Multiplier", "defense"),
            ("Magic Multiplier", "magic"),
            ("Magic Defense Multiplier", "mdefense"),
            ("EXP Multiplier", "exp"),
            ("AP Multiplier", "ap"),
            ("Gil Multiplier", "gil")
        ]

        entries = {}
        for idx, (label_text, key) in enumerate(stats_keys):
            row = idx // 2
            col = (idx % 2) * 2
            ttk.Label(form_frame, text=label_text + ":").grid(row=row, column=col, sticky=tk.W, padx=5, pady=5)
            entry = tk.Entry(form_frame, width=8, bg="#ffffff", fg="#000000", insertbackground="#000000")
            entry.insert(0, "1.0")
            entry.grid(row=row, column=col+1, sticky=tk.W, padx=5, pady=5)
            entries[key] = entry

        def on_apply():
            multipliers = {}
            for key, entry in entries.items():
                val_str = entry.get()
                try:
                    multipliers[key] = float(val_str)
                    if multipliers[key] < 0:
                        raise ValueError()
                except ValueError:
                    messagebox.showerror("Error", f"Invalid multiplier value for {key}. Must be a positive decimal.")
                    return
            
            dialog.destroy()
            self.apply_bulk_scaling(multipliers)

        btn_frame = ttk.Frame(dialog, padding=10)
        btn_frame.pack(fill=tk.X, side=tk.BOTTOM)
        
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy, style="Secondary.TButton").pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="Apply Multipliers", command=on_apply).pack(side=tk.RIGHT, padx=5)

    def apply_bulk_scaling(self, multipliers):
        self.root.config(cursor="wait")
        self.root.update()
        
        try:
            import struct
            num_scenes = self.scene_archive.numScenes()
            modified_count = 0
            
            for scene_idx in range(num_scenes):
                scene = self.scene_archive.getScene(scene_idx)
                data_array = bytearray(scene.data)
                scene_modified = False
                
                for i in range(3):
                    offset = scene.enemyDataOffset + i * scene.enemyDataSize
                    
                    # Read enemy name to see if slot is empty
                    enemy_names = scene.getEnemyNames()
                    if not enemy_names[i].strip():
                        continue
                    
                    # Check if the stats block is effectively zeroed
                    # (e.g. if HP, Level, and Strength are all 0, it's empty)
                    level = data_array[offset + scene.maxStringSize]
                    hp = struct.unpack_from("<I", data_array, offset + scene.maxStringSize + 0x84)[0]
                    if level == 0 and hp == 0:
                        continue
                        
                    scene_modified = True
                    
                    # Scale and clamp each stat
                    # Level (offset maxStringSize) - max 99
                    if level > 0 and multipliers["level"] != 1.0:
                        new_level = int(level * multipliers["level"])
                        new_level = min(max(new_level, 1), 99)
                        struct.pack_into("<B", data_array, offset + scene.maxStringSize, new_level)
                        
                    # Speed (offset maxStringSize + 1) - max 255
                    speed = data_array[offset + scene.maxStringSize + 1]
                    if speed > 0 and multipliers["speed"] != 1.0:
                        new_speed = min(max(int(speed * multipliers["speed"]), 1), 255)
                        struct.pack_into("<B", data_array, offset + scene.maxStringSize + 1, new_speed)
                        
                    # Luck (offset maxStringSize + 2) - max 255
                    luck = data_array[offset + scene.maxStringSize + 2]
                    if luck > 0 and multipliers["luck"] != 1.0:
                        new_luck = min(max(int(luck * multipliers["luck"]), 1), 255)
                        struct.pack_into("<B", data_array, offset + scene.maxStringSize + 2, new_luck)
                        
                    # Evade (offset maxStringSize + 3) - max 255
                    evade = data_array[offset + scene.maxStringSize + 3]
                    if evade > 0 and multipliers["evade"] != 1.0:
                        new_evade = min(max(int(evade * multipliers["evade"]), 1), 255)
                        struct.pack_into("<B", data_array, offset + scene.maxStringSize + 3, new_evade)
                        
                    # Strength (offset maxStringSize + 4) - max 255
                    strength = data_array[offset + scene.maxStringSize + 4]
                    if strength > 0 and multipliers["strength"] != 1.0:
                        new_strength = min(max(int(strength * multipliers["strength"]), 1), 255)
                        struct.pack_into("<B", data_array, offset + scene.maxStringSize + 4, new_strength)
                        
                    # Defense (offset maxStringSize + 5) - max 255
                    defense = data_array[offset + scene.maxStringSize + 5]
                    if defense > 0 and multipliers["defense"] != 1.0:
                        new_defense = min(max(int(defense * multipliers["defense"]), 1), 255)
                        struct.pack_into("<B", data_array, offset + scene.maxStringSize + 5, new_defense)
                        
                    # Magic (offset maxStringSize + 6) - max 255
                    magic = data_array[offset + scene.maxStringSize + 6]
                    if magic > 0 and multipliers["magic"] != 1.0:
                        new_magic = min(max(int(magic * multipliers["magic"]), 1), 255)
                        struct.pack_into("<B", data_array, offset + scene.maxStringSize + 6, new_magic)
                        
                    # Magic Defense (offset maxStringSize + 7) - max 255
                    mdefense = data_array[offset + scene.maxStringSize + 7]
                    if mdefense > 0 and multipliers["mdefense"] != 1.0:
                        new_mdefense = min(max(int(mdefense * multipliers["mdefense"]), 1), 255)
                        struct.pack_into("<B", data_array, offset + scene.maxStringSize + 7, new_mdefense)
                        
                    # MP (offset maxStringSize + 0x7C, 2 bytes) - max 65535
                    mp = struct.unpack_from("<H", data_array, offset + scene.maxStringSize + 0x7C)[0]
                    if mp > 0 and multipliers["mp"] != 1.0:
                        new_mp = min(max(int(mp * multipliers["mp"]), 1), 65535)
                        struct.pack_into("<H", data_array, offset + scene.maxStringSize + 0x7C, new_mp)
                        
                    # HP (offset maxStringSize + 0x84, 4 bytes) - max 4294967295
                    if hp > 0 and multipliers["hp"] != 1.0:
                        new_hp = min(max(int(hp * multipliers["hp"]), 1), 4294967295)
                        struct.pack_into("<I", data_array, offset + scene.maxStringSize + 0x84, new_hp)

                    # EXP (offset maxStringSize + 0x88, 4 bytes) - max 4294967295
                    exp = struct.unpack_from("<I", data_array, offset + scene.maxStringSize + 0x88)[0]
                    if exp > 0 and multipliers["exp"] != 1.0:
                        new_exp = min(max(int(exp * multipliers["exp"]), 1), 4294967295)
                        struct.pack_into("<I", data_array, offset + scene.maxStringSize + 0x88, new_exp)

                    # AP (offset maxStringSize + 0x7E, 2 bytes) - max 65535
                    ap = struct.unpack_from("<H", data_array, offset + scene.maxStringSize + 0x7E)[0]
                    if ap > 0 and multipliers["ap"] != 1.0:
                        new_ap = min(max(int(ap * multipliers["ap"]), 1), 65535)
                        struct.pack_into("<H", data_array, offset + scene.maxStringSize + 0x7E, new_ap)

                    # Gil (offset maxStringSize + 0x8C, 4 bytes) - max 4294967295
                    gil = struct.unpack_from("<I", data_array, offset + scene.maxStringSize + 0x8C)[0]
                    if gil > 0 and multipliers["gil"] != 1.0:
                        new_gil = min(max(int(gil * multipliers["gil"]), 1), 4294967295)
                        struct.pack_into("<I", data_array, offset + scene.maxStringSize + 0x8C, new_gil)
                        
                if scene_modified:
                    scene.data = bytes(data_array)
                    self.scene_archive.setScene(scene_idx, scene)
                    modified_count += 1
            
            # Save the modified scene archive
            self.create_backup(self.standalone_filepath)
            with open(self.standalone_filepath, "wb") as f:
                self.scene_archive.writeToFile(f)
                
            # Refresh currently selected scene in editor UI if there is one
            selected_items = self.file_tree.selection()
            if selected_items and self.selected_file_in_lgp.startswith("Scene #"):
                scene_idx = int(self.selected_file_in_lgp.split("#")[1])
                self.load_battle_scene_editor(scene_idx)
                
            messagebox.showinfo("Success", f"Successfully scaled and saved stats for {modified_count} encounters.\nBackup file created at:\n{self.standalone_filepath}.bak")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed during bulk scaling: {e}")
        finally:
            self.root.config(cursor="")

    def load_materia_ap_editor(self):
        try:
            if not self.materia_combo.get():
                self.materia_combo.current(0)
            self.on_materia_select(None)
            self.show_view(self.materia_editor_view)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load Materia AP Editor: {e}")

    def on_materia_select(self, event):
        if not hasattr(self, 'kernel_archive'):
            return
        try:
            materia_str = self.materia_combo.get()
            if not materia_str:
                return
            materia_id = self.materia_name_to_id[materia_str]
            
            file_obj = self.kernel_archive.getFile(8, 0)
            data = file_obj.getData()
            
            import struct
            offset = materia_id * 20
            record = data[offset:offset+20]
            ap_limits = struct.unpack_from("<4H", record, 0)
            
            # AP limits
            for i, ap_limit in enumerate(ap_limits):
                entry = self.materia_ap_entries[i]
                entry.config(state=tk.NORMAL)
                entry.delete(0, tk.END)
                if ap_limit == 65535:
                    entry.insert(0, "N/A")
                else:
                    entry.insert(0, str(ap_limit * 100))
                    
            # Materia Type (Byte 13)
            m_type = record[13]
            type_map = {
                0: "0: Independent (Default)",
                32: "32: Independent (Stat Boost)",
                33: "33: Independent (Pre-emptive)",
                48: "48: Independent (Long Range)",
                52: "52: Independent (Mega All)",
                64: "64: Independent (EXP. Plus)",
                65: "65: Independent (Gil/Enemy Plus)",
                25: "25: Magic",
                59: "59: Summon",
                22: "22: Command (Steal/Sense)",
                18: "18: Command (Slash-All/Double Cut)",
                51: "51: Command (W-Magic/W-Summon)",
                37: "37: Support (Counter/Absorb)",
                53: "53: Support (All/Quadra)"
            }
            if m_type in type_map:
                self.materia_type_combo.set(type_map[m_type])
            else:
                self.materia_type_combo.set(str(m_type))
                
            # Equip Effect (Byte 12)
            effect_id = record[12]
            self.materia_effect_entry.delete(0, tk.END)
            self.materia_effect_entry.insert(0, str(effect_id))
            
            # Stat Modifier Type (Byte 14)
            mod_type = record[14]
            mod_map = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 8: 7, 9: 8}
            if mod_type in mod_map:
                self.materia_mod_type_combo.current(mod_map[mod_type])
            else:
                self.materia_mod_type_combo.set(str(mod_type))
                
            # Level Modifier Values (Bytes 15-19)
            for i in range(5):
                entry = self.materia_level_mod_entries[i]
                entry.delete(0, tk.END)
                entry.insert(0, str(record[15 + i]))
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to read Materia properties: {e}")
            
    def save_materia_ap_changes(self):
        if not hasattr(self, 'kernel_archive'):
            return
        try:
            materia_str = self.materia_combo.get()
            if not materia_str:
                return
            materia_id = self.materia_name_to_id[materia_str]
            
            file_obj = self.kernel_archive.getFile(8, 0)
            data_array = bytearray(file_obj.getData())
            
            offset = materia_id * 20
            
            # 1. AP Limits
            ap_values = []
            for i in range(4):
                val_str = self.materia_ap_entries[i].get().strip().upper()
                if val_str == "N/A":
                    ap_val = 65535
                else:
                    try:
                        ap_num = int(val_str)
                        if ap_num < 0 or ap_num > 6553500:
                            raise ValueError()
                        ap_val = int(round(ap_num / 100.0))
                        ap_val = min(max(ap_val, 0), 65535)
                    except ValueError:
                        messagebox.showerror("Error", "AP Limit must be a valid integer between 0 and 6,553,500 or N/A.")
                        return
                ap_values.append(ap_val)
                
            import struct
            struct.pack_into("<4H", data_array, offset, *ap_values)
            
            # 2. Materia Type
            type_str = self.materia_type_combo.get().strip()
            if ":" in type_str:
                type_str = type_str.split(":")[0].strip()
            try:
                m_type = int(type_str)
                if not (0 <= m_type <= 255):
                    raise ValueError()
                data_array[offset + 13] = m_type
            except ValueError:
                messagebox.showerror("Error", "Materia Type must be a valid option or integer 0-255.")
                return
                
            # 3. Equip Effect
            try:
                effect_id = int(self.materia_effect_entry.get().strip())
                if not (0 <= effect_id <= 255):
                    raise ValueError()
            except ValueError:
                messagebox.showerror("Error", "Equip Effect ID must be an integer between 0 and 255.")
                return
            data_array[offset + 12] = effect_id
            
            # 4. Stat Modifier Type
            mod_sel = self.materia_mod_type_combo.current()
            mod_map = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 8, 8: 9}
            if mod_sel >= 0:
                data_array[offset + 14] = mod_map[mod_sel]
            else:
                try:
                    mod_type = int(self.materia_mod_type_combo.get().strip())
                    if not (0 <= mod_type <= 255):
                        raise ValueError()
                    data_array[offset + 14] = mod_type
                except ValueError:
                    messagebox.showerror("Error", "Stat Modifier Type must be a valid option or integer 0-255.")
                    return
                    
            # 5. Level Modifier Values
            for i in range(5):
                val_str = self.materia_level_mod_entries[i].get().strip()
                try:
                    val = int(val_str)
                    if not (0 <= val <= 255):
                        raise ValueError()
                except ValueError:
                    messagebox.showerror("Error", f"Level {i+1} modifier value must be an integer between 0 and 255.")
                    return
                data_array[offset + 15 + i] = val
                
            file_obj.setData(bytes(data_array))
            
            self.create_backup(self.standalone_filepath)
            with open(self.standalone_filepath, "wb") as f:
                self.kernel_archive.writeToFile(f)
                
            messagebox.showinfo("Success", f"Materia properties successfully saved (backup created) to:\n{self.standalone_filepath}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save Materia changes: {e}")
            
    def load_file_hex_editor(self, file_path):
        self.current_hex_file_path = file_path
        self.current_hex_kernel_section = None
        try:
            with open(file_path, "rb") as f:
                self.current_hex_bytes = bytearray(f.read())
            self.refresh_hex_editor_display()
            self.show_view(self.hex_editor_view)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load hex data: {e}")
            
    def load_kernel_section_hex_editor(self, sec_idx):
        self.current_hex_file_path = None
        self.current_hex_kernel_section = sec_idx
        try:
            file_obj = self.kernel_archive.fileList[sec_idx]
            self.current_hex_bytes = bytearray(file_obj.getData())
            self.refresh_hex_editor_display()
            self.show_view(self.hex_editor_view)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load kernel section: {e}")
            
    def refresh_hex_editor_display(self):
        self.hex_text_area.config(state=tk.NORMAL)
        self.hex_text_area.delete("1.0", tk.END)
        
        lines = []
        lines.append("Offset    00 01 02 03 04 05 06 07  08 09 0A 0B 0C 0D 0E 0F  Decoded Text")
        lines.append("-" * 77)
        
        data_len = len(self.current_hex_bytes)
        for offset in range(0, data_len, 16):
            chunk = self.current_hex_bytes[offset:offset+16]
            hex_part1 = " ".join(f"{b:02X}" for b in chunk[:8])
            hex_part2 = " ".join(f"{b:02X}" for b in chunk[8:])
            
            if len(chunk) < 16:
                if len(chunk) > 8:
                    hex_part2 += " " * (3 * (16 - len(chunk)))
                else:
                    hex_part1 += " " * (3 * (8 - len(chunk)))
                    hex_part2 = " " * 23
            
            ascii_part = "".join(chr(b) if 32 <= b <= 126 else "." for b in chunk)
            lines.append(f"{offset:08X}  {hex_part1:<23}  {hex_part2:<23}  {ascii_part}")
            
        self.hex_text_area.insert(tk.END, "\n".join(lines))
        self.hex_text_area.config(state=tk.DISABLED)
        
    def apply_hex_changes(self):
        if not hasattr(self, 'current_hex_bytes') or not self.current_hex_bytes:
            return
            
        offset_str = self.hex_offset_entry.get().strip()
        value_str = self.hex_value_entry.get().strip()
        
        if not offset_str or not value_str:
            messagebox.showerror("Error", "Please provide both an offset and new hex values.")
            return
            
        try:
            if offset_str.lower().startswith("0x"):
                offset = int(offset_str, 16)
            else:
                try:
                    offset = int(offset_str, 16)
                except ValueError:
                    offset = int(offset_str)
        except ValueError:
            messagebox.showerror("Error", "Invalid offset format. Use hex (e.g. 1A or 0x1A) or decimal.")
            return
            
        if offset < 0 or offset >= len(self.current_hex_bytes):
            messagebox.showerror("Error", f"Offset is out of bounds. Must be between 0 and {len(self.current_hex_bytes) - 1}.")
            return
            
        try:
            val_bytes = bytearray.fromhex(value_str.replace(" ", ""))
        except ValueError:
            messagebox.showerror("Error", "Invalid hex values. Use space-separated hex bytes, e.g. 'FF 00 AA'.")
            return
            
        if offset + len(val_bytes) > len(self.current_hex_bytes):
            messagebox.showerror("Error", "The size of new values exceeds the file boundary from this offset.")
            return
            
        self.current_hex_bytes[offset:offset+len(val_bytes)] = val_bytes
        self.refresh_hex_editor_display()
        
        line_num = 3 + (offset // 16)
        self.hex_text_area.see(f"{line_num}.0")
        
    def save_hex_changes(self):
        if not hasattr(self, 'current_hex_bytes') or not self.current_hex_bytes:
            return
            
        try:
            if self.current_hex_file_path:
                self.create_backup(self.current_hex_file_path)
                with open(self.current_hex_file_path, "wb") as f:
                    f.write(self.current_hex_bytes)
                
                if self.standalone_mode and self.standalone_filepath:
                    self.create_backup(self.standalone_filepath)
                    with open(self.standalone_filepath, "wb") as f:
                        f.write(self.current_hex_bytes)
                    messagebox.showinfo("Success", f"Hex changes saved successfully (backup created) to standalone file:\n{self.standalone_filepath}")
                else:
                    selected_items = self.file_tree.selection()
                    if selected_items:
                        size = len(self.current_hex_bytes)
                        ext = os.path.splitext(self.current_hex_file_path)[1].lower()
                        self.file_tree.item(selected_items[0], values=(size, ext))
                    messagebox.showinfo("Success", "Hex changes saved to temporary files. Repack LGP to save changes permanently.")
                    
            elif self.current_hex_kernel_section is not None:
                sec_idx = self.current_hex_kernel_section
                file_obj = self.kernel_archive.fileList[sec_idx]
                file_obj.setData(bytes(self.current_hex_bytes))
                
                selected_items = self.file_tree.selection()
                if selected_items:
                    size = file_obj.rawDataSize
                    self.file_tree.item(selected_items[0], values=(size, ".bin"))
                
                self.create_backup(self.standalone_filepath)
                with open(self.standalone_filepath, "wb") as f:
                    self.kernel_archive.writeToFile(f)
                messagebox.showinfo("Success", f"Hex changes saved successfully (backup created) to kernel:\n{self.standalone_filepath}")
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save hex changes: {e}")

            
    def load_equipment_editor(self, sec_idx):
        self.current_equip_section = sec_idx
        
        if sec_idx == 4: # Items
            self.equip_title_val = "Usable Items Editor"
            self.equip_record_size = 28
            self.equip_record_count = 128
            self.equip_names = []
            from PyFF7 import ITEM_DB
            for i in range(128):
                name = ITEM_DB.get((i, 0), f"Unknown Item (0x{i:02x})")
                self.equip_names.append(f"{i:03d}: {name}")
                
        elif sec_idx == 5: # Weapons
            self.equip_title_val = "Weapons Editor"
            self.equip_record_size = 44
            self.equip_record_count = 128
            self.equip_names = []
            from PyFF7 import ITEM_DB
            for i in range(128):
                name = ITEM_DB.get((0x80 + i, 0), f"Unknown Weapon (0x{i:02x})")
                self.equip_names.append(f"{i:03d}: {name}")
                
        elif sec_idx == 6: # Armor
            self.equip_title_val = "Armor Editor"
            self.equip_record_size = 36
            self.equip_record_count = 32
            self.equip_names = []
            from PyFF7 import ITEM_DB
            for i in range(32):
                name = ITEM_DB.get((i, 1), f"Unknown Armor (0x{i:02x})")
                self.equip_names.append(f"{i:03d}: {name}")
                
        elif sec_idx == 7: # Accessories
            self.equip_title_val = "Accessories Editor"
            self.equip_record_size = 16
            self.equip_record_count = 32
            self.equip_names = []
            from PyFF7 import ITEM_DB
            for i in range(32):
                name = ITEM_DB.get((32 + i, 1), f"Unknown Accessory (0x{i:02x})")
                self.equip_names.append(f"{i:03d}: {name}")
                
        else:
            return
            
        self.equip_title_lbl.config(text=self.equip_title_val)
        self.equip_combo.config(values=self.equip_names)
        self.equip_combo.current(0)
        self.on_equip_record_select(None)
        self.show_view(self.equipment_editor_view)
        
    def on_equip_record_select(self, event):
        if not hasattr(self, 'kernel_archive'):
            return
            
        try:
            for widget in self.equip_grid_frame.winfo_children():
                widget.destroy()
                
            record_idx = self.equip_combo.current()
            if record_idx < 0:
                return
                
            sec_idx = self.current_equip_section
            file_obj = self.kernel_archive.fileList[sec_idx]
            data = file_obj.getData()
            
            offset = record_idx * self.equip_record_size
            record_bytes = data[offset:offset+self.equip_record_size]
            
            self.current_record_bytes = bytearray(record_bytes)
            self.equip_entries = []
            
            show_raw = self.show_raw_var.get()
            
            field_configs = {}
            if sec_idx == 4: # Items
                field_configs = {
                    8: ("Name String Offset", "decimal"),
                    10: ("Desc String Offset", "decimal"),
                    12: ("Target Type/Select", "decimal"),
                    14: ("Effect Type", "decimal"),
                    15: ("Effect Amount", "decimal"),
                    16: ("Target Stat (0=HP, 1=MP)", "decimal")
                }
            elif sec_idx == 5: # Weapons
                field_configs = {
                    0: ("Range", "range"),
                    2: ("Attack Modifier", "modifier"),
                    4: ("Attack Power", "decimal"),
                    6: ("Materia Growth", "growth"),
                    8: ("Accuracy %", "decimal"),
                    9: ("Model Index", "decimal"),
                    28: ("Materia Slot #1", "slots"),
                    29: ("Materia Slot #2", "slots"),
                    30: ("Materia Slot #3", "slots"),
                    31: ("Materia Slot #4", "slots"),
                    32: ("Materia Slot #5", "slots"),
                    33: ("Materia Slot #6", "slots"),
                    34: ("Materia Slot #7", "slots"),
                    35: ("Materia Slot #8", "slots")
                }
            elif sec_idx == 6: # Armor
                field_configs = {
                    2: ("Defense", "decimal"),
                    3: ("Magic Defense", "decimal"),
                    4: ("Defense %", "decimal"),
                    5: ("Magic Defense %", "decimal"),
                    9: ("Materia Slot #1", "slots"),
                    10: ("Materia Slot #2", "slots"),
                    11: ("Materia Slot #3", "slots"),
                    12: ("Materia Slot #4", "slots"),
                    13: ("Materia Slot #5", "slots"),
                    14: ("Materia Slot #6", "slots"),
                    15: ("Materia Slot #7", "slots"),
                    16: ("Materia Slot #8", "slots"),
                    17: ("Materia Growth", "growth"),
                    20: ("Equip Mask (Char flags)", "decimal")
                }
            elif sec_idx == 7: # Accessories
                field_configs = {
                    0: ("Stat Bonus Type", "bonus_type"),
                    2: ("Bonus Amount", "decimal"),
                    4: ("Elemental Strength (0=Drain, 1=Null)", "decimal"),
                    5: ("Special Effect (Haste/Fury/etc)", "decimal"),
                    6: ("Elemental Type (01=Fire, 02=Ice...)", "decimal"),
                    8: ("Status Protection Byte 1", "decimal"),
                    9: ("Status Protection Byte 2", "decimal"),
                    10: ("Status Protection Byte 3", "decimal"),
                    11: ("Status Protection Byte 4", "decimal")
                }
                
            grid_cell_idx = 0
            for idx in range(self.equip_record_size):
                has_label = idx in field_configs
                if not has_label and not show_raw:
                    continue
                    
                row = grid_cell_idx // 2
                col = (grid_cell_idx % 2) * 2
                
                config = field_configs.get(idx, (f"Byte {idx:02d}", "decimal"))
                label_text, field_type = config
                
                ttk.Label(self.equip_grid_frame, text=label_text + ":", width=25).grid(row=row, column=col, sticky=tk.W, padx=5, pady=4)
                
                val = record_bytes[idx]
                
                if field_type == "range":
                    widget = ttk.Combobox(self.equip_grid_frame, values=["Normal Range (0x23)", "Long Range (0x03)"], width=20, state="readonly")
                    widget.grid(row=row, column=col+1, sticky=tk.W, padx=5, pady=4)
                    if val == 0x03:
                        widget.current(1)
                    else:
                        widget.current(0)
                        
                elif field_type == "slots":
                    widget = ttk.Combobox(self.equip_grid_frame, values=["None", "Single Slot", "Left Linked", "Right Linked"], width=20, state="readonly")
                    widget.grid(row=row, column=col+1, sticky=tk.W, padx=5, pady=4)
                    if val == 5:
                        widget.current(1)
                    elif val == 6:
                        widget.current(2)
                    elif val == 7:
                        widget.current(3)
                    else:
                        widget.current(0)
                        
                elif field_type == "growth":
                    widget = ttk.Combobox(self.equip_grid_frame, values=["None (0x)", "Normal (1x)", "Double (2x)", "Triple (3x)"], width=20, state="readonly")
                    widget.grid(row=row, column=col+1, sticky=tk.W, padx=5, pady=4)
                    if 0 <= val <= 3:
                        widget.current(val)
                    else:
                        widget.current(1)
                        
                elif field_type == "bonus_type":
                    widget = ttk.Combobox(self.equip_grid_frame, values=["None", "Strength", "Vitality", "Magic", "Spirit", "Dexterity", "Luck"], width=20, state="readonly")
                    widget.grid(row=row, column=col+1, sticky=tk.W, padx=5, pady=4)
                    if val == 0xFF:
                        widget.current(0)
                    elif 0 <= val <= 5:
                        widget.current(val + 1)
                    else:
                        widget.current(0)
                        
                elif field_type == "modifier":
                    widget = ttk.Combobox(self.equip_grid_frame, values=["Standard (17)", "Status-scaling (Tifa) (160)", "HP-scaling (Ultima Weapon) (161)", "Ally-Death-scaling (162)", "Target-Level-scaling (Conformer) (163)"], width=25, state="readonly")
                    widget.grid(row=row, column=col+1, sticky=tk.W, padx=5, pady=4)
                    if val == 17:
                        widget.current(0)
                    elif val == 160:
                        widget.current(1)
                    elif val == 161:
                        widget.current(2)
                    elif val == 162:
                        widget.current(3)
                    elif val == 163:
                        widget.current(4)
                    else:
                        widget.current(0)
                        
                else: # decimal
                    widget = tk.Entry(self.equip_grid_frame, width=15, bg="#ffffff", fg="#000000", insertbackground="#000000")
                    widget.grid(row=row, column=col+1, sticky=tk.W, padx=5, pady=4)
                    widget.insert(0, str(val))
                    
                self.equip_entries.append((widget, field_type, idx))
                grid_cell_idx += 1
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load record details: {e}")
            
    def save_equip_changes(self):
        if not hasattr(self, 'kernel_archive') or self.current_equip_section is None or not hasattr(self, 'current_record_bytes'):
            return
            
        try:
            record_idx = self.equip_combo.current()
            if record_idx < 0:
                return
                
            sec_idx = self.current_equip_section
            file_obj = self.kernel_archive.fileList[sec_idx]
            data_array = bytearray(file_obj.getData())
            
            offset = record_idx * self.equip_record_size
            
            new_bytes = bytearray(self.current_record_bytes)
            for widget, field_type, idx in self.equip_entries:
                if field_type == "range":
                    sel = widget.current()
                    val = 0x03 if sel == 1 else 0x23
                elif field_type == "slots":
                    sel = widget.current()
                    if sel == 1:
                        val = 5
                    elif sel == 2:
                        val = 6
                    elif sel == 3:
                        val = 7
                    else:
                        val = 0
                elif field_type == "growth":
                    val = widget.current()
                elif field_type == "bonus_type":
                    sel = widget.current()
                    val = 0xFF if sel == 0 else (sel - 1)
                elif field_type == "modifier":
                    sel = widget.current()
                    if sel == 0:
                        val = 17
                    elif sel == 1:
                        val = 160
                    elif sel == 2:
                        val = 161
                    elif sel == 3:
                        val = 162
                    elif sel == 4:
                        val = 163
                    else:
                        val = 17
                else: # decimal
                    val_str = widget.get().strip()
                    try:
                        val = int(val_str)
                        if not (0 <= val <= 255):
                            raise ValueError()
                    except ValueError:
                        messagebox.showerror("Error", f"Invalid value '{val_str}' at byte {idx}. Must be a decimal integer between 0 and 255.")
                        return
                        
                new_bytes[idx] = val
                
            data_array[offset:offset+self.equip_record_size] = new_bytes
            file_obj.setData(bytes(data_array))
            
            self.create_backup(self.standalone_filepath)
            with open(self.standalone_filepath, "wb") as f:
                self.kernel_archive.writeToFile(f)
                
            selected_items = self.file_tree.selection()
            if selected_items:
                size = file_obj.rawDataSize
                self.file_tree.item(selected_items[0], values=(size, ".bin"))
                
            messagebox.showinfo("Success", f"Successfully saved modifications to {self.equip_combo.get()} in:\n{self.standalone_filepath}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save equipment changes: {e}")

    def __del__(self):
        # Cleanup temp files when app closes
        if hasattr(self, 'temp_dir') and os.path.exists(self.temp_dir):
            try:
                shutil.rmtree(self.temp_dir)
            except:
                pass

if __name__ == "__main__":
    root = tk.Tk()
    app = FF7ModToolApp(root)
    root.mainloop()
