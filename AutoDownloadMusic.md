Instruksi Sistem

Bertindaklah sebagai Senior Full-Stack Developer dan Windows System Expert. Tugas Anda adalah membuatkan kode lengkap untuk proyek "Automated Music Downloader Web-App" berdasarkan spesifikasi di bawah ini.

Berikan struktur folder proyek, kode untuk Backend, kode untuk Frontend, dan instruksi cara menjalankannya di background Windows.

Ringkasan Proyek

Sebuah aplikasi web lokal yang berjalan di Windows. Pengguna dapat mengunggah file Excel berisi daftar judul lagu/URL. Sistem akan memproses antrean (queue) di latar belakang (background process) untuk mengunduh lagu-lagu tersebut menggunakan sumber (server/platform) dengan library terlengkap dan kecepatan maksimum, disertai sistem fallback jika lagu tidak ditemukan. Frontend hanya berfungsi sebagai Control Panel dan Monitoring yang bersih (clean) dan responsif.

Spesifikasi Utama

1. Frontend (Web Control Panel)

Desain: Sederhana, clean, minimalis, dan modern. Gunakan HTML, CSS (TailwindCSS direkomendasikan), dan Vanilla JS atau React/Vue yang ringan.

Fitur Tema: Memiliki fitur pengubah tema (Light Mode, Dark Mode, dan Auto/System menyesuaikan tema browser pengguna).

Fitur Drag & Drop: Area khusus untuk melakukan drag and drop file Excel (.xlsx atau .xls) yang berisi daftar lagu.

Kontrol Eksekusi: Terdapat tombol "Mulai Download" yang muncul setelah file Excel berhasil divalidasi.

Monitoring & Progress (Real-time):

Menampilkan jumlah total musik yang masuk antrean (akan didownload).

Progress Bar individu per lagu (0 - 100%).

Progress Bar keseluruhan (Overall Progress).

Daftar/List musik yang Sudah Berhasil Didownload.

Daftar/List musik yang Gagal Didownload (beserta alasan singkat).

Gunakan WebSockets (atau polling yang efisien) untuk update progress secara real-time.

2. Backend & Logika Download (Background Process)

Deteksi File: Backend harus bisa membaca file Excel (misalnya menggunakan Pandas atau Openpyxl di Python) dan mengekstrak daftar judul lagu atau artis.

Manajemen Server & Fallback (Sangat Penting):

Gunakan library atau teknik pengunduhan yang mengambil dari sumber dengan database terlengkap tanpa limit kecepatan (misalnya menggunakan yt-dlp untuk mengambil audio kualitas tertinggi dari YouTube Music, SoundCloud, atau Bandcamp).

Logika Fallback: Jika lagu "A" dicari di Server Utama (misal: YouTube Music) tidak ada atau gagal didownload, sistem harus secara otomatis mencari dan mencoba mengunduh dari Server Alternatif 1 (misal: SoundCloud), lalu Server Alternatif 2 (misal: Spotify via SpotDL/YouTube metadata).

Background Execution di Windows:

Proses pengunduhan (Backend) harus berjalan murni di latar belakang (Background Process/Headless) pada sistem Windows.

Tidak boleh ada jendela terminal (CMD/PowerShell) yang pop-up atau mengganggu aktivitas desktop pengguna saat proses unduh berjalan.

Sertakan skrip VBScript (.vbs), PowerShell, atau jadikan Windows Service agar backend berjalan secara tersembunyi (hidden).

3. Hasil Output yang Diharapkan dari Anda (AI)

Mohon berikan:

Arsitektur & Tech Stack: Sebutkan teknologi apa yang Anda pilih (misal: Python FastAPI/Flask untuk Backend, HTML+JS untuk UI, SQLite untuk antrean, yt-dlp untuk engine download).

Struktur Direktori: Tuliskan pohon direktori (directory tree) dari proyek ini.

Source Code:

File Backend (API, pembaca Excel, logika downloader & fallback, WebSocket).

File Frontend (UI yang mencakup Drag n Drop, Theming, dan Progress Bar).

File konfigurasi (requirements.txt / package.json).

Skrip Eksekusi Background: Kode/skrip khusus (misal run_hidden.vbs atau .bat) agar backend berjalan tanpa memunculkan jendela di desktop Windows.

Panduan Instalasi & Penggunaan: Langkah-langkah menjalankan proyek dari nol.

Pastikan kode yang dihasilkan efisien, menangani error handling dengan baik (terutama saat koneksi terputus), dan file musik disimpan dalam folder Downloads yang rapi.