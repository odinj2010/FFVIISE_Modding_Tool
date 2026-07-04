# Final Fantasy VII Steam Edition Mod Tool

A powerful, all-in-one desktop application designed for editing and modding various file formats of the Final Fantasy VII PC (Steam Edition). It features a dark-themed GUI and supports editing textures, enemy stats in battle scenes, materia properties/AP, dialog text, equipment stats, and raw hex data.

## Features

- **LGP Archive Manager**: Extract single files, extract all, replace raw files, and repack/save `.lgp` files (e.g., `flevel.lgp`, `battle.lgp`).
- **Battle Scene Enemy Stats Editor (`scene.bin`)**: 
  - Edit enemy names, HP, MP, Level, Speed, Luck, Evade, Strength, Defense, Magic, and Magic Defense.
  - Scale EXP, AP, Gil, and edit Morph items.
  - Modify drops/steals loot tables, including drop rates.
  - Bulk scale/adjust statistics across enemies.
- **Materia Data Editor (`kernel.bin`)**:
  - Edit AP requirements for levels 2 through 5.
  - Modify Materia Type (Magic, Summon, Support, Independent variations).
  - Configure Equip Effect ID, Stat Modifier Type, and Level modifiers.
- **Field Dialog Text Editor**:
  - Decode, preview, edit, and re-encode dialogue text from field `.dat` files inside `flevel.lgp`.
- **Texture / Asset Viewer (`.tex`)**:
  - View dimensions and color palettes.
  - Export textures to standard PNG format.
  - Replace textures directly from PNG.
- **Equipment & Items Editor (`kernel.bin`)**:
  - Modify stats and properties for weapons, armor, accessories, and usable items.
- **Raw Hex & Text Editor**:
  - View raw files in a monospaced hex layout.
  - Edit specific bytes by offset (in-memory) and save to files.

## Project Structure

```
├── PyFF7/                   # Core LGP, TEX, Field, and Text parsing library
│   ├── field.py
│   ├── lgp.py
│   ├── lzss.py
│   └── ...
├── ff7/                     # Game binary structure libraries (scene.bin, kernel.bin, etc.)
│   ├── scene.py
│   ├── kernel.py
│   └── ...
├── gui.py                   # Main TKinter application logic and layout
├── run.bat                  # PyInstaller compilation batch script
├── FFVIISE_Mod_Tool.spec    # PyInstaller specification file
├── Censored Words Locations.md # Database/manifest of censored words in FF7 dialogue
└── .gitignore               # Git rules for ignoring build artifacts/cache files
```

## Getting Started

### Prerequisites
Make sure you have Python 3 installed. Install the image processing dependency via `pip`:
```bash
pip install Pillow
```

### Running the App
To run the GUI directly:
```bash
python gui.py
```

### Compiling to a Standalone Executable
You can compile the application to a standalone `.exe` using PyInstaller.
1. Install PyInstaller:
   ```bash
   pip install pyinstaller
   ```
2. Run the compilation script:
   ```cmd
   run.bat
   ```
The compiled executable will be located in the `dist/` directory.

## License

This project is open-source and intended for educational and personal modding use. Final Fantasy VII is a registered trademark of Square Enix Co., Ltd.
