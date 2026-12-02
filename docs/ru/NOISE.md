<!-- MBOX-BETA52-DOCS -->
> **Подготовка 1.0.0-beta.5.2.** Целевая публичная версия: versionCode 14. Текущая частная сборка имеет идентификатор 1.0.0-beta.5.1 (versionCode 13); не публиковать её как 5.2. [Статус и условия выпуска](BETA52_STATUS.md).

Noise остаётся внешним аутентифицированным шифрованием MBD2/MBD3. MBD3 добавляет APTCP и аутентифицированную привязку/RESUME. Старые примеры OPEN не являются актуальным контрактом.

> Прежние примеры и наблюдения ниже относятся к описанной версии; сверяйте с текущей архитектурой и фактическим развёртыванием.

# Noise в MBox

<!-- MBOX-BETA4-CURRENT-DOCS -->
> **Версионный контекст:** ниже могут быть исторические наблюдения beta.2/beta.3. В **beta 4** работают прямой QUIC/HTTP3, UDP приложений и резервный HTTPS/Cronet. Актуальные сведения: [Android](ANDROID_BETA4.md), [транспорты](BETA_4_TRANSPORTS.md), [границы безопасности](SECURITY.md). Подписанный APK уже собран и установлен, но физический аудит утечек ещё не завершён.


[English](../NOISE.md)

Suite:

```text
Noise_NKpsk0_25519_AESGCM_SHA256
```

Provisioning: `client_id` + 32-byte PSK + static server X25519 public key. `client_id` входит в prologue; обе стороны генерируют fresh ephemeral X25519. После Noise Split транспорт использует Noise CipherState напрямую. Legacy beta.1 handshake не поддерживается.

Независимый test vector сравнивается byte-for-byte.
