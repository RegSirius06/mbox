# Preview and package the handbook

## Local checks

From the repository root, run `bash tools/check-local.sh --quick` for the same checks as CI's quick step. This needs Bash, Git, Python 3.10+ with SQLite and SSL, Node.js 16+ and Pandoc 3. The server installer does not build the handbook.

On Arch Linux the following command installs only missing or incompatible host packages with pacman, then runs the checks. Omit `--install` for checks without package installation. If an incompatible executable shadows the installed package, check your PATH.

```bash
bash tools/check-local.sh --quick --install
```

For Ubuntu 24.04 use `sudo apt-get update && sudo apt-get install git python3 nodejs pandoc`, then run the quick checks.

Use `bash tools/check-local.sh --full` for the additional server Go tests with race detection, pytest, Android subscription test and lint. On Arch, `--full --install` can also install Go, GCC, python-pytest and JDK 17. Use the Go toolchain from go.mod, CGO enabled, Python 3.11+ for pytest and a JDK 17 environment. Set ANDROID_HOME or configure android/local.properties. Prepare the Android SDK and private HEV library separately. The NDK is needed when rebuilding HEV.

```bash
sdkmanager "platforms;android-36" "build-tools;36.0.0" "ndk;27.3.13750724"
# Only if the private AAR is missing
bash android/tools/build-hev-private.sh
bash tools/check-local.sh --full
```

## Standalone handbook

Run from the project root with Python 3.10+ and Pandoc 3. No remote credentials or network calls are needed. The builder does not enable Pages, change branches or upload anything.

```bash
python3 tools/build-handbook.py
preview=$(mktemp -d)
python3 tools/build-handbook.py --out "$preview/site" --ref "$(git rev-parse HEAD)"
python3 -m http.server 8000 --bind 127.0.0.1 --directory "$preview/site"
```

Visit `http://127.0.0.1:8000/` and `http://127.0.0.1:8000/ru-index.html`. Test both languages, search, narrow screens and the links to repository references. Press Ctrl+C to stop. The output path must be new. The preview renders working-tree pages while external repository links resolve against the specified commit. For publication use a clean checkout of a public tag and pass that tag or its full commit hash as `--ref`.

Only the bilingual pages named in `PAGES` are rendered. If either `docs/security/lean.md` or its Russian counterpart exists, both are required. Other manuals open on GitHub, where they are maintained. Search covers the rendered pages. The build validates local file references in those pages and the two project README files. It does not fetch remote links, test fragments or replace the existing release checks.

When setting up GitHub Pages, use the resulting **site directory only** as the static artifact. Publishing the repository root or the entire docs directory would expose unrelated files and drafts. Review the output and site settings separately before publication.

## Reviewed screenshots and publication

Review all images at full resolution and remove personal data, links, addresses, QR codes, unrelated notifications and metadata. The Android gallery uses fourteen localized PNGs in `docs/assets/android-{en,ru}-*.png`. The Control Center gallery uses the demo screenshots in `docs/assets/admin-*.png`. The builder copies only files listed in `SCREENS` alongside the launcher icon.

After the workflow is on the default branch, select GitHub Actions as the Pages source in the repository settings. When ready, run **Publish MBox handbook** manually on that branch. Only the generated site is uploaded. Pushing a commit, creating a tag or building an APK does not trigger this workflow.

## Предпросмотр без публикации

Из корня проекта выполните команды раздела Standalone handbook. Откройте `http://127.0.0.1:8000/ru-index.html`. Для проверки достаточно Git, Python и Pandoc 3. Остановите просмотр сочетанием Ctrl+C.

Перед коммитом проверьте изображения в полном размере. Уберите личные данные, ссылки, адреса, QR-коды, посторонние уведомления и метаданные. Галерея использует 14 файлов `docs/assets/android-{en,ru}-*.png`. Для панели используйте демонстрационные снимки `docs/assets/admin-*.png`. Помимо иконки сборщик копирует только файлы из `SCREENS`.

Для публикации после переноса изменений в основную ветку выберите GitHub Actions в настройках Pages и вручную запустите **Publish MBox handbook** на основной ветке. Публикуется только собранный сайт. Автоматической публикации при коммите или выпуске APK нет.

## Community pages and offline preview

The English and Russian home pages use the sections starting at the first level-two heading in each handbook README. The cover replaces the repository introduction on the site. Keep those first three task links together. The static site works offline from either index file. Keep both search scripts, the stylesheet and the images next to the HTML files. External downloads, community channels and GitHub references still require a connection.

The help pages link to the existing Telegram group, Issues and the repository. Before enabling Discussion forms, check that the category slugs match the names in `.github/DISCUSSION_TEMPLATE/` on the default branch. Use Q&A for setup questions, Ideas for proposals, and Issues for bugs. Keep private reports out of public forums.

## Сообщество и автономная копия

Для локального просмотра откройте `ru-index.html` или `index.html` из распакованной папки сайта. Не перемещайте HTML отдельно от стилей, изображений и файлов поиска. Внешние ссылки, в том числе загрузка APK, требуют подключения к интернету.

В README руководства на каждом языке оставьте три основных действия в первом разделе второго уровня. Текст над ним на сайте заменяется обложкой. Перед подключением форм Discussions сверьте последние части адресов категорий с именами файлов в `.github/DISCUSSION_TEMPLATE/` основной ветки. Вопросы о настройке относятся к Q&A, предложения к Ideas, ошибки к Issues. Подробности уязвимостей обсуждайте только в закрытом канале.
