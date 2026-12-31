<p align="center">
  <img src="assets/logo.png" alt="Gaviota Logo" width="150" />
</p>

<h1 align="center">Gaviota</h1>

<p align="center">
  <strong>Estudio visual minimalista para PC y Android</strong><br />
  <em>Minimalist visual studio for PC & Android</em>
</p>

<p align="center">
  <a href="#-español">Español</a> · <a href="#-english">English</a>
</p>

---

## 🇪🇸 Español

### ¿Qué es Gaviota?

**Gaviota** es una aplicación descargable (sin necesidad de navegador ni servidores externos) que toma cualquier foto ya hecha y la transforma en dos estilos artísticos:

1. **Boceto hecho a lápiz** con 5 niveles/estilos de detalle:
   - *Boceto suave*, *Lápiz clásico*, *Grafito detallado*, *Hiperdetallado* y *Carboncillo*.
   - Ajustes finos en tiempo real: nivel de detalle, sombreado de grafito, contraste, textura y tono de papel (blanco o crema).
2. **Imagen o video en código ASCII respetando los colores originales**:
   - Exportación como **imagen (PNG / JPG)**, **texto coloreado (HTML)** o **video animado (MP4 / GIF)**.
   - 5 conjuntos de caracteres (*Clásico*, *Detallado*, *Bloques*, *Terminal / Matrix*, *Binario*) y 4 fondos.
   - 4 estilos de animación para video: *Lluvia Matrix a color*, *Revelado progresivo*, *Caracteres vivos* y *Enfoque progresivo*.

### Instalación (Descarga directa desde GitHub Releases)

Ve a la pestaña **[Releases](../../releases)** del repositorio y descarga el archivo para tu dispositivo:

- **Windows (PC):** descarga `Gaviota-windows-x86_64.exe` y ejecútalo directamente (no requiere instalar Python).
- **Linux (PC):** descarga `Gaviota-linux-x86_64`, dale permisos de ejecución y ábrelo:
  ```bash
  chmod +x Gaviota-linux-x86_64
  ./Gaviota-linux-x86_64
  ```
- **Teléfono (Android):** descarga `Gaviota-android.apk` en tu teléfono, habilita *Instalar apps desconocidas* si Android lo solicita, e instálalo. Las imágenes y GIFs guardados se almacenan en `Pictures/Gaviota`.

### Ejecutar desde el código fuente

```bash
git clone <URL_DEL_REPOSITORIO>
cd Gaviota-app
python3 -m venv .venv
source .venv/bin/activate  # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
gaviota
```

### Compilar ejecutables localmente

- **PC (Linux / Windows):**
  ```bash
  pip install pyinstaller
  pyinstaller --clean --noconfirm gaviota.spec
  ```
- **Android (APK con Buildozer en Linux):**
  ```bash
  pip install buildozer
  mkdir -p android_build/assets
  cp mobile/main.py mobile/buildozer.spec android_build/
  cp -r src/gaviota android_build/gaviota
  cp assets/logo.png android_build/assets/logo.png
  cd android_build && buildozer android debug
  ```

---

## 🇬🇧 English

### What is Gaviota?

**Gaviota** is a standalone downloadable application for **PC (Windows & Linux)** and **Android** (no web browser or external servers required) that turns any existing photo into two artistic outputs:

1. **Pencil Sketch** with 5 detail presets:
   - *Soft Sketch*, *Classic Pencil*, *Detailed Graphite*, *Hyper-detailed*, and *Charcoal*.
   - Real-time fine-tuning sliders: detail level, graphite shading, contrast, paper grain, and warm cream paper toggle.
2. **Color-Preserving ASCII Art (Image & Video)**:
   - Export as **image (PNG / JPG)**, selectable **colored HTML**, or **animated video (MP4 / GIF)**.
   - 5 character sets (*Classic*, *Detailed*, *Blocks*, *Terminal / Matrix*, *Binary*) and 4 background styles.
   - 4 animation effects for video: *Colored Matrix Rain*, *Progressive Reveal*, *Living Characters*, and *Progressive Focus*.

### Installation (Direct download from GitHub Releases)

Open the **[Releases](../../releases)** page and download the build for your device:

- **Windows (PC):** download `Gaviota-windows-x86_64.exe` and double-click to run (no Python installation needed).
- **Linux (PC):** download `Gaviota-linux-x86_64`, mark it executable, and run:
  ```bash
  chmod +x Gaviota-linux-x86_64
  ./Gaviota-linux-x86_64
  ```
- **Phone (Android):** download `Gaviota-android.apk` on your phone, allow *Install unknown apps* if prompted, and install. Exported images and animated GIFs are saved in `Pictures/Gaviota`.

### Run from source

```bash
git clone <REPOSITORY_URL>
cd Gaviota-app
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
gaviota
```

### Automated GitHub Releases

Pushing a version tag (e.g. `git tag v0.1.0 && git push origin v0.1.0`) triggers [`.github/workflows/release.yml`](.github/workflows/release.yml), which automatically tests, builds, and attaches `Gaviota-linux-x86_64`, `Gaviota-windows-x86_64.exe`, and `Gaviota-android.apk` to the GitHub Release.
