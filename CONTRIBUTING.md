# Contributing to PROJECT BLACKOUT

Thank you for your interest in contributing to **PROJECT BLACKOUT**!

## 🛠️ Development Setup

### Desktop Companion App
```bash
git clone https://github.com/vyoma/project-blackout.git
cd project-blackout
pip install -r desktop/requirements.txt
python -m unittest discover desktop/tests
```

### Android Client
Open `android/` directory in Android Studio (Gradle 8.0+, JDK 17+).

---

## 📝 Pull Request Guidelines

1. Create a feature branch (`git checkout -b feature/my-feature`).
2. Ensure all unit tests pass (`python -m unittest discover desktop/tests`).
3. Maintain clean code structure and follow Python PEP 8 / Kotlin coding standards.
4. Submit a Pull Request describing your changes.
