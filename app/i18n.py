"""Tiny i18n layer. All user-facing text goes through t(key, **kwargs).

Language resolution order:
1. TRITON_LANG environment variable (handy for `TRITON_LANG=en python main.py`)
2. app._lang_default.DEFAULT_LANG, written by build.py before each PyInstaller
   build so the TR and EN .exe each default to their own language without
   needing an env var set on the end user's machine.
3. "tr"
"""

from __future__ import annotations
import os

try:
    from app._lang_default import DEFAULT_LANG
except ImportError:
    DEFAULT_LANG = "tr"

LANG = os.environ.get("TRITON_LANG", DEFAULT_LANG).strip().lower()
if LANG not in ("tr", "en"):
    LANG = "tr"

_TR: dict[str, str] = {
    "app_title": "Triton",

    # toolbar and list
    "btn_add_files": "Dosya ekle",
    "btn_add_folder": "Klasör ekle",
    "btn_clear_list": "Listeyi temizle",
    "empty_title": "Dosyaları buraya bırak",
    "empty_formats": "MP4 · MP3 · WAV · JPG · PNG · PDF · DOCX · PPTX · XLSX …",
    "file_count_one": "{count} dosya",
    "file_count_other": "{count} dosya",
    "skipped_files": "{count} atlandı (desteklenmiyor ya da zaten ekli)",
    "bulk_placeholder": "Hepsini çevir",
    "bulk_applied": "{applied}/{total} dosya {fmt} olarak ayarlandı",
    "show_more": "{step} dosya daha göster ({hidden} gizli)",
    "tooltip_remove": "Listeden kaldır",

    # row status
    "status_converting": "Dönüştürülüyor…",
    "status_save": "Kaydet",
    "status_error": "Hata",
    "conversion_error_title": "Dönüştürme hatası — {name}",

    # footer
    "convert": "Dönüştür",
    "convert_n": "Dönüştür ({count})",
    "converting_progress": "Dönüştürülüyor {done}/{total}",
    "save_all": "Hepsini kaydet ({count})",
    "save_ready": "Hazır olanları kaydet ({count})",
    "summary_result": "{done} tamamlandı, {failed} hata",
    "output_folder_name": "Triton Çıktıları",

    # engines
    "engines_title": "Dönüştürme motorları",
    "back": "Geri",
    "engine_ffmpeg_name": "FFmpeg",
    "engine_ffmpeg_meta": "Video ve ses  ·  sisteme kurulmaz",
    "engine_docs_name": "Belge motoru",
    "engine_docs_meta": "Word · Excel · PowerPoint · ODT → PDF",
    "engine_docs_status": "Dahili",
    "engine_docs_status_nobrowser": "Edge veya Chrome yok",
    "engine_libreoffice_name": "LibreOffice",
    "engine_libreoffice_meta": "Eski biçimler  ·  isteğe bağlı  ·  ≈700 MB",
    "engine_ready": "Hazır",
    "engine_not_ready": "Kurulu değil",
    "engine_optional_missing": "Kurulu değil",
    "engine_recheck": "Yeniden kontrol et",
    "engine_download": "İndir",
    "engine_install": "Kur",
    "ffmpeg_download_failed_title": "FFmpeg indirilemedi",
    "ffmpeg_downloading": "FFmpeg indiriliyor…",
    "ffmpeg_downloading_pct": "FFmpeg indiriliyor… %{pct}",
    "ffmpeg_extracting": "FFmpeg çıkarılıyor…",
    "ffmpeg_ready_status": "FFmpeg hazır.",
    "libreoffice_already_ready": "LibreOffice zaten hazır.",
    "libreoffice_setup_title": "LibreOffice kurulumu",
    "libreoffice_setup_body": "LibreOffice'in resmi indirme sayfası tarayıcıda "
        "açıldı.\n\nİndirdiğiniz .msi dosyasını çalıştırıp kurulumu tamamlayın, "
        "sonra bu ekrandaki 'Yeniden kontrol et' düğmesine basın.",

    # dialogs
    "dialog_select_file": "Dosya seç",
    "dialog_supported_files": "Desteklenen dosyalar",
    "dialog_all_files": "Tüm dosyalar",
    "dialog_select_folder": "Klasör seç",
    "dialog_select_default_folder": "Kaydetme klasörünü seç",
    "dialog_save_as": "Farklı kaydet",
    "dialog_select_download_folder": "Kaydedilecek klasörü seç",
    "no_files_to_download": "Kaydedilecek tamamlanmış dosya yok.",

    # errors raised by converters (shown in the row's error dialog)
    "err_ffmpeg_missing": "FFmpeg kurulu değil. Sağ üstteki FFmpeg göstergesine "
        "tıklayıp indirin.",
    "err_ffmpeg_failed": "FFmpeg hatası:\n{detail}",
    "err_ffmpeg_windows_only": "FFmpeg otomatik indirme yalnızca Windows için "
        "yapılandırıldı. Lütfen ffmpeg'i kendiniz kurup PATH'e ekleyin.",
    "err_ffmpeg_bad_package": "İndirilen FFmpeg paketinde çalıştırılabilir dosya bulunamadı.",
    "err_unsupported_image_format": "Desteklenmeyen görsel biçimi: {ext}",
    "err_unsupported_pdf_conversion": "Desteklenmeyen PDF dönüşümü: {src} -> {dst}",
    "err_libreoffice_missing": "Bu dönüşüm için isteğe bağlı LibreOffice gerekiyor "
        "(≈700 MB). Sağ üstteki LibreOffice göstergesinden kurabilirsiniz.",
    "err_no_browser": "PDF oluşturmak için Microsoft Edge veya Google Chrome gerekiyor.",
    "err_pdf_print": "PDF oluşturulamadı: tarayıcı çıktı üretmedi.",
    "err_doc_read": "Dosya işlenemedi: {detail}",
    "docs_rows_hidden": "… ve {count} satır daha (PDF'te gösterilmiyor)",
    "err_libreoffice_failed": "LibreOffice hatası:\n{detail}",
    "err_libreoffice_no_output": "LibreOffice çıktı dosyası oluşturmadı.",
    "err_unsupported_conversion": "{src} -> {dst} dönüşümü desteklenmiyor.",

    # --- windows integration ------------------------------------------------
    "nav_settings": "Ayarlar",
    "nav_download": "Video indir",

    # video download
    "dl_title": "Video indir",
    "dl_intro": "YouTube · Instagram · TikTok",
    "dl_link_placeholder": "https://…",
    "dl_paste": "Yapıştır",
    "dl_quality_label": "Kalite",
    "dl_quality_best": "En iyi kalite",
    "dl_quality_2160": "4K (2160p)",
    "dl_quality_1440": "1440p",
    "dl_quality_1080": "1080p",
    "dl_quality_720": "720p",
    "dl_quality_480": "480p",
    "dl_quality_360": "360p",
    "dl_quality_audio": "Sadece ses (MP3)",
    "dl_cookies_label": "Tarayıcı oturumu",
    "dl_cookies_none": "Kullanma",
    "dl_cookies_hint": "Giriş isteyen videolar için",
    "dl_button": "İndir",
    "dl_button_busy": "İndiriliyor…",
    "dl_status_idle": "Linki yapıştır ve İndir'e bas.",
    "dl_status_fetching": "Video bilgileri alınıyor…",
    "dl_status_downloading": "İndiriliyor %{pct}  ·  {speed}  ·  kalan {eta}",
    "dl_status_merging": "Görüntü ve ses birleştiriliyor…",
    "dl_status_done": "İndirildi: {title}",
    "dl_status_failed": "İndirme başarısız oldu.",
    "dl_err_title": "İndirme başarısız",
    "dl_err_no_link": "Lütfen geçerli bir video linki yapıştır.",
    "dl_err_members": "Bu video kanal üyelerine özel. Üye olduğun hesapla tarayıcıda oturum açıp "
        "«Tarayıcı oturumu»ndan o tarayıcıyı seç.",
    "dl_err_cookies": "Tarayıcı oturumu okunamadı. Seçtiğin tarayıcıyı tamamen kapatıp tekrar dene "
        "ya da başka bir tarayıcı seç.",
    "dl_err_login": "Bu içerik giriş istiyor. Oturum açık olduğun tarayıcıyı «Tarayıcı oturumu»ndan seç.",
    "dl_err_unsupported": "Bu link desteklenmiyor. Videonun kendi sayfasının linkini yapıştırdığından emin ol.",
    "dl_err_network": "Sunucuya ulaşılamadı. İnternet bağlantını kontrol et.",
    "settings_title": "Windows entegrasyonu",
    "ctx_menu_label": "Triton ile dönüştür",
    "ctx_menu_name": "Sağ tık menüsü",
    "ctx_menu_desc": "Windows 11'de «Daha fazla seçenek göster» altında",
    "hotkey_name": "Hızlı pencere kısayolu",
    "hotkey_desc": "Explorer'da seçili dosyalarla küçük pencereyi açar",
    "hotkey_change": "Değiştir",
    "hotkey_prompt": "Tuş kombinasyonuna bas",
    "hotkey_cancel_hint": "vazgeçmek için Esc",
    "hotkey_need_modifier": "Ctrl, Alt veya Shift ile birlikte bir tuşa bas.",
    "hotkey_taken": "{combo} kaydedilemedi; başka bir uygulama kullanıyor olabilir.",
    "startup_name": "Windows ile başlat",
    "startup_desc": "Kısayol her oturumda hazır olur",
    "agent_running": "Arka planda çalışıyor",
    "agent_stopped": "Arka planda çalışmıyor",
    "settings_windows_only": "Bu ayarlar yalnızca Windows'ta çalışır.",

    # quick window
    "quick_title": "Triton — hızlı dönüştür",
    "quick_empty": "Dosyaları buraya bırak",
    "quick_hint_hotkey": "ya da Explorer'da seç ve {combo}",
    "quick_hint_plain": "ya da Explorer'da dosyaya sağ tıkla",
    "quick_convert": "Dönüştür ({count})",
    "quick_save": "Kaydet ({count})",
    "quick_saved": "{count} dosya kaydedildi",
    "quick_dest_source": "Dosyanın kendi klasörüne kaydedilir",
    "quick_open_folder": "Klasörü aç",
    "quick_open_main": "Tüm pencere",
    "quick_failed": "{count} dosya dönüştürülemedi",
    "quick_more_files": "+{count} dosya daha",

    # tray
    "tray_quick": "Hızlı pencere",
    "tray_open_main": "Triton'u aç",
    "tray_quit": "Çıkış",

    # --- home and appearance ------------------------------------------------
    "home_convert_title": "DOSYA DÖNÜŞTÜR",
    "home_convert_meta": "Dosyaları buraya bırak",
    "home_download_title": "VİDEO İNDİR",
    "home_download_meta": "Linki yapıştır",
    "section_appearance": "GÖRÜNÜM",
    "section_windows": "WINDOWS",
    "section_engines": "MOTORLAR",
    "theme_name": "Tema",
    "theme_desc": "Açık ve koyu zemin arasında geçiş",
    "theme_dark": "Koyu",
    "theme_light": "Açık",
}

_EN: dict[str, str] = {
    "app_title": "Triton",

    # toolbar and list
    "btn_add_files": "Add files",
    "btn_add_folder": "Add folder",
    "btn_clear_list": "Clear list",
    "empty_title": "Drop files here",
    "empty_formats": "MP4 · MP3 · WAV · JPG · PNG · PDF · DOCX · PPTX · XLSX …",
    "file_count_one": "{count} file",
    "file_count_other": "{count} files",
    "skipped_files": "{count} skipped (unsupported or already added)",
    "bulk_placeholder": "Convert all to",
    "bulk_applied": "{applied} of {total} set to {fmt}",
    "show_more": "Show {step} more ({hidden} hidden)",
    "tooltip_remove": "Remove from list",

    # row status
    "status_converting": "Converting…",
    "status_save": "Save",
    "status_error": "Failed",
    "conversion_error_title": "Conversion failed — {name}",

    # footer
    "convert": "Convert",
    "convert_n": "Convert ({count})",
    "converting_progress": "Converting {done}/{total}",
    "save_all": "Save all ({count})",
    "save_ready": "Save finished ({count})",
    "summary_result": "{done} done, {failed} failed",
    "output_folder_name": "Triton Output",

    # engines
    "engines_title": "Conversion engines",
    "back": "Back",
    "engine_ffmpeg_name": "FFmpeg",
    "engine_ffmpeg_meta": "Video and audio  ·  never installed system-wide",
    "engine_docs_name": "Document engine",
    "engine_docs_meta": "Word · Excel · PowerPoint · ODT → PDF",
    "engine_docs_status": "Built in",
    "engine_docs_status_nobrowser": "No Edge or Chrome",
    "engine_libreoffice_name": "LibreOffice",
    "engine_libreoffice_meta": "Legacy formats  ·  optional  ·  ≈700 MB",
    "engine_ready": "Ready",
    "engine_not_ready": "Not installed",
    "engine_optional_missing": "Not installed",
    "engine_recheck": "Check again",
    "engine_download": "Download",
    "engine_install": "Install",
    "ffmpeg_download_failed_title": "FFmpeg download failed",
    "ffmpeg_downloading": "Downloading FFmpeg…",
    "ffmpeg_downloading_pct": "Downloading FFmpeg… {pct}%",
    "ffmpeg_extracting": "Extracting FFmpeg…",
    "ffmpeg_ready_status": "FFmpeg ready.",
    "libreoffice_already_ready": "LibreOffice is already ready.",
    "libreoffice_setup_title": "LibreOffice setup",
    "libreoffice_setup_body": "LibreOffice's official download page opened in "
        "your browser.\n\nRun the downloaded .msi to finish the install, then "
        "press 'Check again' on this screen.",

    # dialogs
    "dialog_select_file": "Select files",
    "dialog_supported_files": "Supported files",
    "dialog_all_files": "All files",
    "dialog_select_folder": "Select folder",
    "dialog_select_default_folder": "Choose where to save",
    "dialog_save_as": "Save as",
    "dialog_select_download_folder": "Choose a folder to save into",
    "no_files_to_download": "No finished files to save.",

    # errors raised by converters (shown in the row's error dialog)
    "err_ffmpeg_missing": "FFmpeg isn't installed. Click FFmpeg at the top right "
        "to download it.",
    "err_ffmpeg_failed": "FFmpeg error:\n{detail}",
    "err_ffmpeg_windows_only": "Automatic FFmpeg download is only set up for "
        "Windows. Please install ffmpeg yourself and add it to PATH.",
    "err_ffmpeg_bad_package": "No executables found inside the downloaded FFmpeg package.",
    "err_unsupported_image_format": "Unsupported image format: {ext}",
    "err_unsupported_pdf_conversion": "Unsupported PDF conversion: {src} -> {dst}",
    "err_libreoffice_missing": "This conversion needs the optional LibreOffice "
        "(≈700 MB). You can install it from the LibreOffice indicator at the top right.",
    "err_no_browser": "Microsoft Edge or Google Chrome is required to create PDFs.",
    "err_pdf_print": "Couldn't create the PDF: the browser produced no output.",
    "err_doc_read": "Couldn't process the file: {detail}",
    "docs_rows_hidden": "… and {count} more rows (not shown in the PDF)",
    "err_libreoffice_failed": "LibreOffice error:\n{detail}",
    "err_libreoffice_no_output": "LibreOffice did not produce an output file.",
    "err_unsupported_conversion": "{src} -> {dst} conversion is not supported.",

    # --- windows integration ------------------------------------------------
    "nav_settings": "Settings",
    "nav_download": "Download video",

    # video download
    "dl_title": "Download video",
    "dl_intro": "YouTube · Instagram · TikTok",
    "dl_link_placeholder": "https://…",
    "dl_paste": "Paste",
    "dl_quality_label": "Quality",
    "dl_quality_best": "Best quality",
    "dl_quality_2160": "4K (2160p)",
    "dl_quality_1440": "1440p",
    "dl_quality_1080": "1080p",
    "dl_quality_720": "720p",
    "dl_quality_480": "480p",
    "dl_quality_360": "360p",
    "dl_quality_audio": "Audio only (MP3)",
    "dl_cookies_label": "Browser session",
    "dl_cookies_none": "Don't use",
    "dl_cookies_hint": "For videos that ask you to sign in",
    "dl_button": "Download",
    "dl_button_busy": "Downloading…",
    "dl_status_idle": "Paste a link and press Download.",
    "dl_status_fetching": "Getting video details…",
    "dl_status_downloading": "Downloading {pct}%  ·  {speed}  ·  {eta} left",
    "dl_status_merging": "Merging video and audio…",
    "dl_status_done": "Downloaded: {title}",
    "dl_status_failed": "The download failed.",
    "dl_err_title": "Download failed",
    "dl_err_no_link": "Please paste a valid video link.",
    "dl_err_members": "This video is for channel members only. Sign in to the browser with the account "
        "that has the membership and pick that browser under “Browser session”.",
    "dl_err_cookies": "Couldn't read the browser session. Close the selected browser completely and try "
        "again, or pick another browser.",
    "dl_err_login": "This content needs a sign-in. Pick the browser you're signed in with under “Browser session”.",
    "dl_err_unsupported": "This link isn't supported. Make sure it's the link to the video's own page.",
    "dl_err_network": "Couldn't reach the server. Check your internet connection.",
    "settings_title": "Windows integration",
    "ctx_menu_label": "Convert with Triton",
    "ctx_menu_name": "Right-click menu",
    "ctx_menu_desc": "Under “Show more options” on Windows 11",
    "hotkey_name": "Quick window shortcut",
    "hotkey_desc": "Opens the small window with whatever Explorer has selected",
    "hotkey_change": "Change",
    "hotkey_prompt": "Press a key combination",
    "hotkey_cancel_hint": "Esc to cancel",
    "hotkey_need_modifier": "Press a key together with Ctrl, Alt or Shift.",
    "hotkey_taken": "Couldn't register {combo}; another app may be using it.",
    "startup_name": "Start with Windows",
    "startup_desc": "Keeps the shortcut ready after every sign-in",
    "agent_running": "Running in the background",
    "agent_stopped": "Not running in the background",
    "settings_windows_only": "These settings only work on Windows.",

    # quick window
    "quick_title": "Triton — quick convert",
    "quick_empty": "Drop files here",
    "quick_hint_hotkey": "or select them in Explorer and press {combo}",
    "quick_hint_plain": "or right-click a file in Explorer",
    "quick_convert": "Convert ({count})",
    "quick_save": "Save ({count})",
    "quick_saved": "Saved {count} files",
    "quick_dest_source": "Saved next to the original file",
    "quick_open_folder": "Open folder",
    "quick_open_main": "Full window",
    "quick_failed": "{count} files failed",
    "quick_more_files": "+{count} more",

    # tray
    "tray_quick": "Quick window",
    "tray_open_main": "Open Triton",
    "tray_quit": "Quit",

    # --- home and appearance ------------------------------------------------
    "home_convert_title": "CONVERT FILES",
    "home_convert_meta": "Drop files here",
    "home_download_title": "DOWNLOAD VIDEO",
    "home_download_meta": "Paste a link",
    "section_appearance": "APPEARANCE",
    "section_windows": "WINDOWS",
    "section_engines": "ENGINES",
    "theme_name": "Theme",
    "theme_desc": "Switch between a light and a dark ground",
    "theme_dark": "Dark",
    "theme_light": "Light",
}

_STRINGS = {"tr": _TR, "en": _EN}


def t(key: str, **kwargs) -> str:
    s = _STRINGS[LANG].get(key) or _TR.get(key, key)
    return s.format(**kwargs) if kwargs else s


def tn(key: str, count: int, **kwargs) -> str:
    """Plural-aware lookup: uses `<key>_one` for exactly 1, else `<key>_other`."""
    return t(f"{key}_{'one' if count == 1 else 'other'}", count=count, **kwargs)
