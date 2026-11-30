# Тэнгэр Трайвэл вэб сайт

Аяллын жагсаалт (Supabase), «AI туслах» чат (OpenAI), админ хэсэгтэй вэб сайт.
Зөвхөн Python-ий стандарт сан ашигладаг: нэмэлт сан суулгах шаардлагагүй.

## Өөрийн компьютер дээр ажиллуулах

1. `.env.example` файлыг хуулж `.env` гэж нэрлээд утгуудаа бөглөнө.
2. Терминалд: `python3 server.py`
3. Хөтчөөр: http://localhost:3000 (админ: http://localhost:3000/admin)

## AIDO Lab-д байршуулах

Python 3.10 буюу түүнээс шинэ хувилбар ашиглана.

| Тохиргоо | Команд |
| --- | --- |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `python server.py` |

Платформ `PORT` өгвөл сервер тэр порт дээр `0.0.0.0` хаягаар хүсэлт хүлээн авна.
Сервер тохиргоог орчны хувьсагчаас уншина. Компьютер дээр ажиллуулах үед дутуу утгыг `.env` файлаас авна.

Платформын орчны хувьсагчийн тохиргоонд дараах утгуудыг оруулна.

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY` (`sb_publishable_...` түлхүүр)
- `SUPABASE_SECRET_KEY` (`sb_secret_...` түлхүүр)
- `OPENAI_API_KEY`
- `CHIMEGE_TOKEN` (яриаг текст болгох боломжийг ашиглах үед)

## Анх удаа тохируулах

Сайт Supabase-ийн `tours` болон `travel_admins` хүснэгтийг ашиглана.

1. Шинэ Supabase төсөлд хүснэгтүүдийг үүсгэхдээ SQL Editor дээр `supabase_trips.sql`, `supabase_admins.sql` файлуудыг ажиллуулна.
2. Админ нэмэхдээ `python3 create_admin.py` ажиллуулна.

Өмнөх `trips` эсвэл `admins` хүснэгттэй төсөлд харгалзах `SUPABASE_TRIPS_TABLE=trips` эсвэл `SUPABASE_ADMINS_TABLE=admins` тохиргоог нэмнэ.
