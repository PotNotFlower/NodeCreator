# Установка

## Готовая версия для Windows

1. Откройте [последний релиз](https://github.com/PotNotFlower/NodeCreator/releases/latest).
2. Скачайте файл `NodeCreator.exe` из раздела **Assets**.
3. Запустите скачанный файл двойным щелчком.

Это самостоятельная Windows-сборка: Python и командная строка для запуска не нужны. Схемы сохраняются в выбранные вами JSON-файлы.

## Запуск из исходного кода

Установите Python 3 и запустите в папке проекта:

```powershell
python main.py
```

Дополнительные библиотеки для запуска из исходного кода не требуются.

## Сборка EXE

Для сборки на Windows установите Python и PyInstaller, затем выполните в папке проекта:

```powershell
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name NodeCreator main.py
```

Готовый файл появится в папке `dist`.
