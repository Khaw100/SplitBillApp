# Feature map: SplitBill

Peta fitur dari sudut pandang pemakai. Kalau ada permintaan "yang di kanan
atas", semua orang dan agent menunjuk fitur yang sama, lalu bisa membuktikan
fitur itu jalan.

Live: https://splitbill.rakhawiratama.com (`splitbill-web` :3200,
`splitbill-api` :8300, SQLite `./data/app.db`).

## 1. Login pemilik
`/login` → POST `/auth/login` → cookie `sb_session` (TimestampSigner pakai
`SECRET_KEY`). Semua endpoint `/bills*` butuh cookie ini.
Cek: `GET /me` tanpa cookie harus 401.

## 2. Daftar bill
`/` menampilkan bill terbaru. Endpoint: `GET /bills`.
Cek: `GET /bills` tanpa cookie 401, dengan cookie 200 list.

## 3. Bill baru dari struk
`/new` → unggah foto struk → `POST /parse` (vision LLM lewat Wipiii Hub) →
item + total terisi → `POST /bills`. Bill yang sudah ada bisa diganti nama
lewat `PATCH /bills/{id}`.
Cek: `POST /bills` dengan item + peserta, lalu `GET /bills/{id}`.

## 4. Detail bill + pembagian
`/bill/{id}` menampilkan item, peserta, dan hasil per orang
(`GET /bills/{id}/result`). Pajak/service dibagi proporsional ke item yang
benar-benar diklaim, jadi jumlah per orang selalu sama dengan total bill.

## 5. Peserta mencentang itemnya
Link bayar `POST /bills/{id}/paylink/{peserta}` → `/pay/{token}`. Peserta
mencentang item sendiri (`POST /pay/{token}/claim`), lalu `my_total`
mengikuti centang itu.

## 6. Klaim sudah bayar + persetujuan host
`POST /pay/{token}/submit` (dengan bukti transfer) → host meninjau lewat
`POST /bills/{id}/review/{peserta}` → `GET /bills/{id}/status`.

## 7. Link bagikan
`POST /bills/{id}/share` → `/s/{share_id}` (reuse, tidak menumpuk baris).
Cek: `GET /share/{id}` publik 200.

## 8. Privasi host
Kalau host bukan pemilik (`host_is_owner = 0`), payload `/pay/{token}` dan
`/share/{id}` wajib **tanpa** nomor rekening dan nomor HP. Datanya difilter
`_host_of()` di `api/main.py`, bukan di UI.
Cek: `tools/verify.py` membuat bill host non-owner dan memastikan
`host.accounts == []`, `host.phone == ""`.

## 9. Profil pembayaran dari Hub
Nama, HP, dan rekening berasal dari Wipiii Hub (app config + Common Codes),
bukan dari app ini. Tidak ada layar setting di dalam app.

---

## Cara membuktikan perubahan

```bash
make check    # ruff + tsc --noEmit + 3 check deterministik (tools/check.py)
make verify   # 12 cek ke app hidup, termasuk privasi + total; bill uji dihapus lagi
make shot     # screenshot 390x844 ke evidence/ + console.txt
```

## Aturan yang dijaga mesin

| Rule | Apa yang dijaga | Pesan kegagalan mengarahkan ke |
|---|---|---|
| `R1 tailwind-stale` | `web/public/tw.css` lebih tua dari kelas Tailwind yang berubah (dev tidak build otomatis) | `cd web && npx @tailwindcss/cli -i app/globals.css -o public/tw.css --minify` |
| `R2 host-privacy` | `accounts`/`phone` disusun di luar `_host_of()`/`read_settings()` | kirim payload host lewat `_host_of(d)` |
| `R3 route-auth` | endpoint selain `/auth/`, `/pay/`, `/share/`, `/proof/` wajib `require_user` | tambahkan `Depends(require_user)` |
| ruff (`E4,E7,E9,F,B,UP,I`) | import mati, raise tanpa `from`, bug umum | `uvx ruff check --fix api tools` |
| `tsc --noEmit` | type error di `web/` | perbaiki type, jangan `@ts-ignore` |

Pre-commit hook menjalankan ruff, `tools/check.py`, dan `tsc`.

## Catatan yang belum ditutup

Bill lama bergaya `assignments` (dibuat sebelum flow centang item) punya pay
page dengan `my_total = 0` selama belum ada claim, sedangkan `/result` sudah
punya angka. `tools/verify.py` menandainya sebagai NOTE, bukan FAIL, supaya
tidak jadi check yang selalu merah. Kalau mau, fallback-nya bisa dibuat:
pay page memakai `_split_result` saat `assignments` tidak kosong.
