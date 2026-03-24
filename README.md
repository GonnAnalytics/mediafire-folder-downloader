# 🔥 MediaFire Folder Downloader

A desktop GUI tool to download entire MediaFire folders at once.
MediaFire's free tier only allows downloading one file at a time — this tool bypasses that limitation.

## Download

👉 **[Get the latest release](https://github.com/GonnAnalytics/mediafire-folder-downloader/releases/latest)**

Download `MediaFireDownloader.exe` and run it — no installation required.

## Features

- Lists all files in any public MediaFire folder
- Checkboxes to select individual files
- Sequential (one by one) or parallel (simultaneous) download modes
- Per-file progress panel in parallel mode (collapsible)
- Download history: visited folders and downloaded files, saved to disk
- Dark theme, built with Python + tkinter

## Usage

1. Paste a public MediaFire folder URL
2. Click **Search files**
3. Check the files you want to download
4. Choose a destination folder
5. Choose download mode and click **Download selected**

### Supported URL format

```
https://www.mediafire.com/folder/FOLDER_KEY/FolderName
```

## License

MIT — free to use, modify, and distribute.

---

## Español

Herramienta de escritorio para descargar carpetas completas de MediaFire de una sola vez.

## Descarga

👉 **[Descargar última versión](https://github.com/GonnAnalytics/mediafire-folder-downloader/releases/latest)**

Descargá `MediaFireDownloader.exe` y ejecutalo — no requiere instalación.

## Uso

1. Pegá la URL de una carpeta pública de MediaFire
2. Hacé clic en **Buscar archivos**
3. Marcá los archivos que querés descargar
4. Elegí la carpeta de destino y el modo de descarga
5. **Descargar seleccionados**

---

<details>
<summary>Running from source (developers)</summary>

Requires Python 3.13+ and the following packages:

```bash
pip install -r requirements.txt
python mediafire_downloader_gui.py
```

Or double-click `instalar_y_ejecutar.bat` on Windows.

</details>
