# Triton

*[Türkçe](#türkçe) | [English](#english)*

---

## Türkçe

Bilgisayarda yerel çalışan, çok formatlu dosya dönüştürücü. İnternete dosya
göndermez — tüm dönüşümler kendi makinenizde yapılır.

### Arayüz

Uygulama açıldığında iki şey sorar: **dosya dönüştür** ya da **video indir**.
Dosyaları pencereye bırakırsan soruyu atlayıp doğrudan dönüştürme listesine düşer.

Tasarım tek renktir — siyah, gri ve beyaz. Hem koyu hem açık zemin vardır,
**Ayarlar → Görünüm**'den değişir ve seçim hatırlanır. Başlıklar uygulamayla
birlikte gelen Space Grotesk ile dizilir (SIL Open Font License 1.1, bkz.
[`assets/fonts/OFL.txt`](assets/fonts/OFL.txt)); font sisteme kurulmaz, yalnızca
uygulama çalışırken yüklenir.

### Web sürümü

Aynı arayüzün tarayıcıda çalışan hâli: **[triton-converter.vercel.app](https://triton-converter.vercel.app)**.
Dosyalar sunucuya yüklenmez, dönüşüm tarayıcıda yapılır (kaynak: [`web/`](web)).
Masaüstü sürümünden farkları: PowerPoint, eski `.doc/.ppt/.rtf` ve `.odp` yok; PDF → Word yalnızca metni
taşır; video/ses için FFmpeg (≈30 MB) ilk kullanımda indirilir, masaüstüne göre yavaştır ve dosya başına 1 GB sınırı vardır.

### Windows entegrasyonu

Sağ üstteki **Ayarlar** düğmesinden iki kısayol açılabilir:

- **Sağ tık menüsü:** Explorer'da bir dosyaya sağ tıklayınca «Triton ile dönüştür»
  çıkar. Windows 11'de klasik menüdedir: sağ tık → Daha fazla seçenek göster
  (ya da Shift+sağ tık).
- **Hızlı pencere kısayolu:** Varsayılanı `Ctrl+Alt+T`. Explorer'da seçili dosyalar
  doğrudan küçük pencereye düşer; pencereye sürükleyip bırakmak da olur. Kısayolun
  çalışması için Triton saat alanında bekler, «Windows ile başlat» ile her oturumda
  hazır olur.

Hızlı pencerede dönüştürülen dosyalar kaynak dosyanın klasörüne kaydedilir. Kayıt
defteri girdileri yalnızca kullanıcı hesabına yazılır (`HKEY_CURRENT_USER`), yönetici
izni gerekmez ve anahtar aynı ekrandan kapatılınca geri silinir.

### Video indirme

Açılıştaki **Video indir** kutusu YouTube, Instagram, TikTok ve yt-dlp'nin desteklediği
diğer sitelerden linkle indirme ekranını açar: link yapıştır, kaliteyi seç (en iyi, 4K'ya
kadar, ya da sadece MP3), indir. Görüntü ve ses Triton'un kendi FFmpeg'i ile tek MP4'te
birleştirilir; FFmpeg yoksa ilk indirmede otomatik iner. Üyelere özel ya da giriş isteyen
videolar için «Tarayıcı oturumu»ndan oturum açık olduğun tarayıcı seçilir; Triton yalnızca
hesabının zaten izleyebildiği videoları indirebilir.

### Desteklenen formatlar

- **Video:** mp4, mkv, avi, mov, webm, flv, wmv, m4v, mpg, ts, 3gp (+ videodan ses çıkarma)
- **Ses:** mp3, wav, flac, aac, ogg, m4a, wma, opus, aiff
- **Görsel:** jpg, png, webp, bmp, gif, tiff, ico (+ görsel → PDF)
- **Belge:** pdf, docx, doc, odt, rtf, txt, pptx, ppt, odp, xlsx, xls, ods, csv, pdf → docx/görsel

### Çalıştırma

```
run.bat
```

İlk çalıştırmada sanal ortam kurulur ve bağımlılıklar otomatik indirilir.

### Dönüştürme motorları

Motorların durumu ve kurulumu **Ayarlar → Motorlar** altındadır.

- **Video/ses (FFmpeg):** "İndir" ile otomatik iner; sisteme kurulmaz, yalnızca
  uygulamanın kendi klasörüne iner.
- **Belgeler (dahili motor):** docx, xlsx/xls/csv, pptx, odt ve txt dosyalarını
  PDF'e çevirir (ayrıca xlsx ↔ csv, xls → xlsx, txt ↔ docx). Küçük Python
  kütüphaneleriyle HTML'e çevirip sistemdeki Edge veya Chrome ile PDF'e basar;
  **kurulum gerektirmez**. Metin, tablo ve görseller korunur; sayfa düzeni,
  üst/alt bilgi ve özel yazı tipleri birebir korunmaz (PowerPoint metin kutuları
  ve görselleri konumlarıyla çıkar, tema renkleri/madde işaretleri yaklaşıktır).
- **LibreOffice (isteğe bağlı):** Yalnızca eski `.doc`/`.ppt`/`.rtf`/`.odp`/`.ods`
  dosyaları ve Office biçimleri arası dönüşümler için gerekir; sayfa düzenini en
  sadık koruyan motordur. Yaklaşık 700 MB yer kaplar, Triton onsuz da çalışır.
  Kur düğmesi resmi indirme sayfasını tarayıcıda açar.
- **PDF ↔ görsel, PDF → docx:** Ek kurulum gerekmez (Pillow, PyMuPDF, python-docx
  ile Python içinde çalışır).

### Geliştirme

```
py -3 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py
```

### Diller

Arayüz Türkçe ve İngilizce olarak mevcut (`app/i18n.py`). Geliştirirken
`TRITON_LANG=en` ortam değişkeniyle geçici olarak değiştirilebilir.

### .exe derleme

```
.venv\Scripts\pip install pyinstaller
.venv\Scripts\python build.py            # Türkçe: dist\Triton.exe
.venv\Scripts\python build.py --lang en  # İngilizce: dist\Triton-EN.exe
```

Her biri tek dosya halinde oluşur (~51 MB; PyMuPDF, yt-dlp ve belge
kütüphaneleri dahil). `Triton.spec` dosyası derleme ayarlarını tutar; `assets/`
klasörü (yazı tipi ve simgeler dahil) ve gerekli özel paketler
(`customtkinter`, `tkinterdnd2`, `pymupdf`, `comtypes`) otomatik olarak pakete
girer.

### Lisans

Tüm hakları saklıdır (All Rights Reserved). Kaynak kod yalnızca
görüntüleme amaçlıdır; kopyalanamaz, değiştirilemez veya dağıtılamaz.
Derlenmiş uygulama kişisel, ticari olmayan kullanım için olduğu gibi
kullanılabilir. Ayrıntılar için [LICENSE](LICENSE) dosyasına bakın.

---

## English

A local, multi-format file converter for your computer. It never sends
files anywhere — every conversion runs on your own machine.

### The interface

Opening the app asks one thing: **convert a file** or **download a video**.
Dropping files on the window skips the question and goes straight to the list.

The design has no colour in it — black, grey and white. Both a dark and a light
ground ship; switch them under **Settings → Appearance**, and the choice is
remembered. Headings are set in Space Grotesk, which ships with the app (SIL Open
Font License 1.1, see [`assets/fonts/OFL.txt`](assets/fonts/OFL.txt)); the font is
never installed, only loaded while the app runs.

### Web version

The same interface in the browser: **[triton-converter.vercel.app](https://triton-converter.vercel.app)**.
Files are not uploaded; conversion runs in your browser (source: [`web/`](web)).
Differences from the desktop app: no PowerPoint, legacy `.doc/.ppt/.rtf` or `.odp`; PDF → Word carries text only;
video/audio use FFmpeg (≈30 MB) downloaded on first use, which is slower than desktop and capped at 1 GB per file.

### Windows integration

Two shortcuts can be switched on from the **Settings** button at the top right:

- **Right-click menu:** right-click a file in Explorer and you get
  “Convert with Triton”. On Windows 11 it lives in the classic menu:
  right-click → Show more options (or Shift+right-click).
- **Quick window shortcut:** `Ctrl+Alt+T` by default. Files selected in Explorer
  drop straight into the small window, and you can drag files onto it too. Triton
  waits in the notification area so the shortcut is ready; “Start with Windows”
  keeps it ready after every sign-in.

Files converted in the quick window are saved next to the original. The registry
entries are written to the current user only (`HKEY_CURRENT_USER`), need no
administrator rights, and are removed again when the switch is turned off.

### Video download

The **Download video** field on the landing screen opens a screen for downloading by link from
YouTube, Instagram, TikTok and the other sites yt-dlp supports: paste a link, pick a
quality (best, up to 4K, or MP3 only), download. Video and audio are merged into one MP4
with Triton's own FFmpeg, which is downloaded on first use if it's missing. For
members-only or sign-in videos, pick the browser you're signed in with under
“Browser session”; Triton can only download videos your account can already watch.

### Supported formats

- **Video:** mp4, mkv, avi, mov, webm, flv, wmv, m4v, mpg, ts, 3gp (+ extracting audio from video)
- **Audio:** mp3, wav, flac, aac, ogg, m4a, wma, opus, aiff
- **Image:** jpg, png, webp, bmp, gif, tiff, ico (+ image → PDF)
- **Documents:** pdf, docx, doc, odt, rtf, txt, pptx, ppt, odp, xlsx, xls, ods, csv, pdf → docx/image

### Running

```
run.bat
```

On first launch it creates a virtual environment and installs dependencies automatically.

### Conversion engines

Engine status and installation live under **Settings → Engines**.

- **Video/audio (FFmpeg):** Downloaded automatically with the "Download"
  button — into the app's own folder only, never installed system-wide.
- **Documents (built-in engine):** Converts docx, xlsx/xls/csv, pptx, odt and
  txt to PDF (plus xlsx ↔ csv, xls → xlsx, txt ↔ docx). Small Python libraries
  turn the file into HTML and the Edge or Chrome already on your system prints
  it to PDF, so **nothing to install**. Text, tables and images are kept; exact
  page layout, headers/footers and custom fonts are not (PowerPoint text boxes
  and pictures keep their positions; theme colours and bullets are approximate).
- **LibreOffice (optional):** Only needed for old `.doc`/`.ppt`/`.rtf`/`.odp`/`.ods`
  files and conversions between Office formats; it is the engine that keeps
  page layout most faithfully. Takes about 700 MB, and Triton works without it.
  The install button opens the official download page in your browser.
- **PDF ↔ image, PDF → docx:** No extra install needed (runs in pure
  Python via Pillow, PyMuPDF, python-docx).

### Development

```
py -3 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py
```

### Languages

The UI is available in Turkish and English (`app/i18n.py`). While
developing, switch it temporarily with the `TRITON_LANG=en` environment
variable.

### Building the .exe

```
.venv\Scripts\pip install pyinstaller
.venv\Scripts\python build.py            # Turkish: dist\Triton.exe
.venv\Scripts\python build.py --lang en  # English: dist\Triton-EN.exe
```

Each build is a single file (~51 MB; includes PyMuPDF, yt-dlp and the document
libraries). `Triton.spec` holds the build configuration; the `assets/` folder
(font and icons included) and the packages that need explicit collection
(`customtkinter`, `tkinterdnd2`, `pymupdf`, `comtypes`) are bundled in
automatically.

### License

All Rights Reserved. The source code is provided for viewing purposes
only and may not be copied, modified, or distributed. The compiled
application may be used as-is for personal, non-commercial purposes. See
[LICENSE](LICENSE) for details.
