# DEPENDENCY INVENTORY

**Target:** Audit Dependensi & Versi Library Seluruh Komponen  
**Tanggal:** 4 November 2026  

---

## 1. BACKEND PYTHON / FASTAPI
File acuan: `requirements.txt` & `pyproject.toml`
| Package | Versi Teruji | Fungsi |
|---|---|---|
| `fastapi` | `>=0.117,<1.0` | Framework web REST API async |
| `uvicorn[standard]` | `>=0.30,<1.0` | ASGI Web Server (dikonfigurasi 2 worker) |
| `pydantic` | `^2.0` | Validasi skema request dan response data |
| `pydantic-settings` | `>=2.0,<3.0` | Manajemen environment variables terpusat |
| `pyjwt` | `>=2.8,<3.0` | Native JWT token encoder/decoder |
| `passlib[bcrypt]` / `bcrypt` | `>=4.0,<5.0` | Hashing password terstandar industri |
| `asyncpg` / `psycopg2-binary` | `^2.9` / `^3.1` | PostgreSQL database driver berkecepatan tinggi |
| `openpyxl` | `>=3.1,<4.0` | Modul import dan preview file Excel kost |
| `python-multipart` | `>=0.0.9,<1.0` | Parser form upload multipart (avatar/foto) |
| `httpx` | `>=0.27,<1.0` | HTTP client async |
| `pytest` | `>=8.0,<9.0` | Automated test suite runner |

---

## 2. DOCKER ENGINE & SISTEM OPERASI VPS
| Komponen | Versi Target | Catatan |
|---|---|---|
| OS | Ubuntu 24.04.5 LTS | Kernel Linux 6.8+ |
| Docker Engine | `27.x+` | Repositori resmi Docker CE |
| Docker Compose | `v2.29+` | Docker Compose Plugin |
| Nginx | `1.27-alpine` | Reverse proxy container |
| PostgreSQL | `16-alpine` | Database engine container |

---

## 3. FRONTEND NEXT.JS (LANDING & ADMIN)
| Library | Versi |
|---|---|
| `next` | `15.x` / `14.x` |
| `react` | `19.x` / `18.x` |
| `tailwindcss` | `^3.4` |
| `lucide-react` | Icons package |

---

## 4. ANDROID MOBILE APP
| Komponen | Versi |
|---|---|
| Android Gradle Plugin (AGP) | `8.7+` |
| Gradle | `8.9+` |
| Min SDK | `24` (Android 7.0) |
| Target SDK | `34` (Android 14) |
| Retrofit2 | `2.9.0` |
| OkHttp3 | `4.12.0` |
| Gson | `2.10.1` |
