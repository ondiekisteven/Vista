# Vista

A project to replace easy worship in Pipeline Media Room, for rendering Hymns without a background. 

## Generating .exe executable
```cmd
pyinstaller --name Vista --onefile --windowed --icon assets\icon.ico --add-data "lyrics.json;." --add-data "assets;assets" main.py
```
