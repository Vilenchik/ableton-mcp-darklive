# DarkLive — MCP-сервер для Ableton Live 12

Собственный сервер для управления Ableton Live 12 из Claude: темп, дорожки, клипы, ноты, устройства, параметры в единицах Live, микшер, сайдчейн, автоматизация, аранжировка, анализ звука.

- Remote Script: папка `DarkLive`, порт **9879**, работает рядом с другими серверами Ableton.
- MCP-сервер: `darklive-mcp`, 186 инструментов `live_*`, 204 команды. Полный список — в `docs/TOOLS.md`, подробное англ. описание — в `README.md`.

## Возможности

| Что | Инструменты |
|---|---|
| Транспорт, дорожки, сцены, клипы, ноты, локаторы | `live_transport_*`, `live_tracks_*`, `live_scene_*`, `live_clip_*`, `live_cue_*` |
| Паттерны барабанов по именам пэдов, аккорды по символам и ступеням, арпеджио | `live_clip_write_pattern`, `live_clip_write_chords`, `live_clip_write_arp` |
| Устройства и параметры по имени, значения в единицах Live («-6 dB», «800 Hz», «30 %») | `live_device_*` |
| Синонимы микса: `Mix` ↔ `Dry/Wet` ↔ `DryWet` ↔ `wetDry` | любой инструмент с `parameter` |
| Плагины, включая Serum 2 и другие VST3 больше 128 параметров, без ручного Configure | `live_plugin_*` |
| Микшер в dB, маршрутизация, сайдчейн по имени дорожки | `live_mixer_*`, `live_routing_*` |
| Автоматизация клипов; запись в Arrangement сама нажимает «Back to Arrangement» | `live_automation_*` |
| Аранжировка: клипы, секции из сцен, перенос и копирование | `live_arrangement_*` |
| Take lanes: создать, переименовать, клип на lane | `live_take_*` |
| Евклидовы ритмы, tintinnabuli (Пярт), phase shift (Райх), additive (Гласс) | `live_compose_euclid`, `live_compose_process` |
| Нео-римановская гармония, следующий аккорд, гармонизация, контрмелодия, проверка теории | `live_harmony_explore`, `live_theory_*` |
| Мотивы: поиск повторов, обращение, ракоход, увеличение (ритм сохраняется) | `live_motif_find`, `live_motif_transform` |
| `.mid`: просмотр, импорт в клип, экспорт клипа | `live_midi_inspect`, `live_midi_import`, `live_midi_export` |
| Проверка, что инструмент звучит: тестовая нота плюс meter дорожки | `live_device_check_sound` |
| Запись и резэмплинг, анализ звука (LUFS, true peak, спектр, сравнение с референсом) | `live_record_*`, `live_audio_analyze` |
| Сэмплы и Splice | `live_sample_*`, `live_splice_*` |

Генераторы и теория принимают клип (`track` + `slot` или `clip`) и пишут результат в клип-цель (`target_track` + `target_slot`). Пустой слот получает новый клип. Без цели инструмент возвращает ноты списком. Названия нот считаются от C4 = 60; в Live эта нота называется C3.

## Безопасность

- Удаляющие инструменты (`live_tracks_delete`, `live_device_delete`, `live_clip_delete`, `live_scene_delete`, `live_arrangement_delete_clip`, `live_cue_delete`, `live_automation_clear`) без `confirm=true` только показывают, что будет удалено.
- Режим только для чтения: `"read_only": true` в `config.json` Remote Script.
- `eval.python` выключен по умолчанию (`--allow-eval` при установке включает).
- Подключение только с этого компьютера и по токену; сеть — по желанию.
- Каждое изменение — один шаг Undo в Live.

## Что технически невозможно (Live 12.4.5 Python API)

Сверено с дампом API в `docs/LIVE_API_DUMP_12.4.5.md`:

- follow actions клипов и сцен: в API нет `follow_action_*` (проверено на Live 12.4.6);
- сохранение сета и экспорт или рендер: нет команд. Вместо экспорта — запись в реальном времени `live_record_resample`;
- назначение параметров на макросы рэка: нет `macro_map`;
- создание огибающей прямо в Arrangement-клипе. Остаётся запись в реальном времени `live_automation_record`. Приём с carrier-клипом (огибающая в Session-клипе, затем копия в Arrangement) проверен на Live 12.4.6 и **не работает**: Live теряет огибающую на дорожке с устройствами;
- источник сайдчейна у Glue, Gate и Multiband Dynamics: в API он есть только у Compressor;
- больше 128 параметров плагина (Serum 2, Pro-Q 4): видны только параметры, добавленные через Configure. Для Serum 2 в `plugin_maps/` уже есть карта параметров.

**Доступно как свойства устройства** (это не параметры, поэтому в списке параметров их нет). Читаются через `live_device_properties`, пишутся через `live_device_set_properties`:

- Wavetable: `oscillator_1_wavetable_category/index`, `unison_mode`, `unison_voice_count`, `mono_poly`;
- Drift: `voice_mode_index`, `voice_count_index` и вся mod matrix (`mod_matrix_*`);
- Hybrid Reverb: `ir_category_index`, `ir_file_index`, `ir_decay_time`;
- Roar: `routing_mode_index`;
- Shifter: `pitch_mode_index` (Formant);
- Simpler: `playback_mode`, `voices`, `retrigger`.

## Установка (Windows)

Нужны Ableton Live 12 и [uv](https://docs.astral.sh/uv/). В PowerShell:

```powershell
git clone https://github.com/Vilenchik/ableton-mcp-darklive.git DarkLive; cd DarkLive
uv run -p 3.11 --no-project python installers\install.py --uv --no-splice
```

Что делает установщик:

- копирует `remote_script\DarkLive` в `Documents\Ableton\User Library\Remote Scripts\DarkLive` и пишет туда `config.json` с токеном;
- ставит MCP-сервер в `%USERPROFILE%\.darklive\venv`;
- регистрирует `darklive` в Claude Desktop (другие серверы не трогает);
- кладёт скилл в `%USERPROFILE%\.claude\skills\darklive`.

`--dry-run` показывает все действия и ничего не пишет.

После установки:

1. Перезапустить Ableton Live.
2. Preferences → Link, Tempo & MIDI → Control Surface → **DarkLive** (Input/Output: None). Внизу Live появится «DarkLive … ready on port 9879».
3. Полностью закрыть и снова открыть Claude Desktop.
4. Для Claude Code: `claude mcp add --scope user darklive -- %USERPROFILE%\.darklive\venv\Scripts\darklive-mcp.exe`.

Другой сервер Ableton (например на порту 9877) можно оставить в соседнем слоте Control Surface: порты разные.

## Разработка

```powershell
uv venv -p 3.11 .venv
uv pip install -p .venv -e ".\mcp_server[dev]"
.venv\Scripts\python -m pytest -q tests
.venv\Scripts\python installers\gen_tools_doc.py
```

Тесты идут на фейковом модуле `Live` (`tests/live_stub`). Проверки на настоящем Live: `tests/integration_check.py`, когда Live запущен с DarkLive.

## Лицензия

[MIT](LICENSE) © 2026 Vilenchik. Проект независимый и не связан с Ableton, Anthropic, Splice и производителями плагинов.
