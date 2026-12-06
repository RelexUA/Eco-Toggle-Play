# EcoToggle

[English](README.md)

Лёгкое приложение для трея Windows, которое переключает ПК между Eco и Performance одним кликом: план питания и частоту обновления экрана сразу вместе.

## Возможности

- Один клик по значку в трее: ECO ⇄ PERFORMANCE
- ECO: план Power saver и 60 Гц
- PERFORMANCE: план Ultimate Performance и максимальная частота, которую поддерживает монитор
- Значок в трее показывает текущий режим (зелёный лист = ECO, оранжевая молния = PERFORMANCE)
- Частоты определяются автоматически, их можно переопределить в `config.json`
- Автозапуск включается в меню трея

## Установка

1. Скачайте установщик из Releases.
2. Запустите его и следуйте шагам.

## Настройки

Необязательно. Чтобы переопределить найденные частоты, создайте `config.json` в `%LOCALAPPDATA%\EcoToggle`:

```json
{ "eco_hz": 60, "perf_hz": 144 }
```

## Сборка из исходников

1. Установите [Python](https://www.python.org/downloads/) и [Inno Setup](https://jrsoftware.org/isdl.php) 6.6 или новее.
2. Запустите `build.bat`.
3. Откройте `installer.iss` в Inno Setup и нажмите Compile. Установщик появится в папке `installer`.

Запуск без сборки: `pip install -r requirements.txt`, затем `pythonw eco_toggle.py`.

## Требования и ограничения

- Windows 10/11.
- Переключается только основной монитор.
- Мигает ли экран при смене частоты, зависит от монитора и драйвера.
- Если плана Ultimate Performance нет, приложение создаёт его с заводскими настройками Microsoft. Если Windows не разрешает (некоторые ноутбуки с Modern Standby), используется High performance или Balanced.
- Каждое переключение записывает, что произошло, в `eco_toggle.log` в `%LOCALAPPDATA%\EcoToggle`. Приложите его, когда сообщаете о проблеме.

## Лицензия

[MIT](LICENSE) © 2026 RelexUA
