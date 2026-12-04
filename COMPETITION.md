# Konkurs

Nowa zakładka używa tego samego detektora, kolejki i plików `/s<id>.csv` oraz `/m<id>.json` co zwykły pomiar. GPIO pozostają bez zmian. Frontend jest identyczny w obu katalogach.

## API

- `POST /api/competition/start`: `{"player":"Gracz 1","duration_s":15}`. Domyślny czas 15 s, dozwolone 10/15/30/60 s. Nazwa po obcięciu brzegowych spacji: 1–80 bajtów UTF-8, bez znaków sterujących. Niepoprawne dane: 400; aktywna sesja: 409.
- `GET /api/competition/results`: `{"complete":true,"results":[...]}`. Strumieniuje wszystkie zapisane ukończone konkursy z LittleFS, bez limitu listy historii. Frontend sortuje próby malejąco po liczbie klaśnięć osobno dla wybranego limitu; remisy mają wspólne miejsce.
- `GET /api/status`: zachowuje dotychczasowe pola; dodaje `mode` (`normal`/`competition`), `player`, `competition_duration_ms`, `remaining_ms`, `countdown` (3/2/1, potem 0), `completed`, `stopping`, `window_start_us`, `window_end_us`. Podczas przygotowania stan to `armed`; `countdown:0` oznacza sygnał/ochronę. Znaczniki okna są ustalone po wyłączeniu buzzera; przed ich ustaleniem API zwraca `null`.
- Dotychczasowy `POST /api/session/stop` przerywa konkurs; `/reset` zapisuje przerwaną próbę i czyści widok. Nowy Start podczas aktywnej sesji zwraca 409. Aktualizacja konfiguracji podczas konkursu zwraca 409.
- Podsumowania historii i szczegóły dodają pola konkursowe. Metadane bez `mode` są odczytywane jako `normal`.

## Czas i kolejka

ESP32 odlicza 3 s monotonicznie. Po faktycznym wyłączeniu 300 ms buzzera dodaje 150 ms ochrony; potem ustala dokładne okno `[start_us, end_us)`. Przy opóźnieniu obsługi HTTP przygotowanie może potrwać dłużej, ale okno pomiaru zawsze ma wybraną długość. Czas systemowy i JavaScript nie sterują oknem.

Zadanie audio publikuje postęp dopiero po FFT i wysłaniu zdarzenia. Logika odczytuje postęp przed opróżnieniem kolejki i zapisuje wynik po potwierdzeniu przetworzenia końca okna. Zdarzenie sprzed końca zalicza się również po czasie; zdarzenie na końcu lub późniejsze jest odrzucane. Stop skraca okno i oznacza próbę jako nieukończoną. Stop obsłużony po upływie limitu zachowuje ukończenie.

Kolejka ma 2464 wpisy (60000 / REFRACTORY_MS + 64), więcej niż maksymalna liczba zdarzeń 60 s konkursu przy czasie refrakcji 25 ms z aktualnego maina. To chroni zdarzenia podczas synchronicznych transferów HTTP. Zwiększa zużycie RAM o około 38 KiB względem poprzedniej kolejki; wymaga weryfikacji na ESP32.

DEMO korzysta z symulowanych zdarzeń i `localStorage`, wyraźnie opisuje ranking jako DEMO. Wyniki ESP32 pochodzą z LittleFS. Brak dostępu do pełnego endpointu wyników jest pokazywany jako niedostępny ranking, bez zastępowania ograniczoną historią.

Testy i scenariusze sprzętowe: [tests/README.md](tests/README.md).

## Weryfikacja po scaleniu maina

Zachowano obsługę I2S z `driver/i2s_std.h`, buzzer aktywowany stanem LOW, czas refrakcji 25 ms i bramkę częstotliwości 100–3000 Hz. W detektorze przywrócono warunek zbocza narastającego: dłuższy dźwięk powyżej progu nie może zwiększać wyniku co 25 ms. Osobne impulsy nadal podlegają czasowi refrakcji.

Test C++ kompiluje również rzeczywistą funkcję `logicTask` i `beep`, z atrapami urządzenia i serwera HTTP. Sprawdza polaryzację buzzera, start po faktycznym wyłączeniu i ochronie, kolejkę na granicy okna oraz opóźnienie serwera. Pełny test Chrome z mockiem API po scaleniu przeszedł. Nie wykonano pełnej kompilacji Arduino ani prób na fizycznym ESP32.
