# Changelog

## [1.2.0](https://github.com/angellfear/alice-emulator/compare/v1.1.0...v1.2.0) (2026-12-15)


### Features

* авторизация в сервисах — QR-вход Яндекса в панели, мультиаккаунты и копилка токенов колонок ([a122eed](https://github.com/angellfear/alice-emulator/commit/a122eed6e4595b6345627440e97bfc6e6fd37919))
* ветка /v3 обновлений прошивки ([f57d78e](https://github.com/angellfear/alice-emulator/commit/f57d78ef0234870c7cdf54af4a60b52b5ddca6b5))
* генерируемые ответы семейства поиска, sba urlinfo и кеш аватар — «Эмуляция» отвечает сама; push-канал живёт: ts подписки — срок действия (now + 8 часов, как у настоящего канала), кадры открытия точные по живому мосту (ping + один subscribed messenger-prod), кадры обеих сторон в журнале трафика ([ce4c5a2](https://github.com/angellfear/alice-emulator/commit/ce4c5a29924b384ec60b5f916b6ea651f560ac79))
* заметка об ограничении входа в карточке аккаунта и честные подписи Spotify без Premium ([50a7d07](https://github.com/angellfear/alice-emulator/commit/50a7d07f8c6a982f7f0d1844dc47d76b3f878b4e))
* кадры push-канала xiva в журнале трафика ([ae9fefc](https://github.com/angellfear/alice-emulator/commit/ae9fefc530b900649c1d9d6f555d373525600ba1))
* карточка приложения get_app_info — свои из каталога, чужие живым Яндексом ([ac92186](https://github.com/angellfear/alice-emulator/commit/ac92186cf753cc820ff592e2372e2beae28d2fb3))
* опознавание колонок только автоматическое ([f30672b](https://github.com/angellfear/alice-emulator/commit/f30672bc1f584c25ae4c8c20deed0b48b5aaffea))
* перехват домена эмулятора только для колонок ([d84bd8c](https://github.com/angellfear/alice-emulator/commit/d84bd8c9d820b5309f3c7fdc724fb69cee6ea880))
* стрим-режим панели — размазывание серийников, публичных адресов, идентификаторов и токенов; правка DOM маскируется до отрисовки кадра, поля — только по чувствительному значению; локальные адреса и порты видны; галочка в «Настройки → Сервер», состояние в localStorage ([58e2f36](https://github.com/angellfear/alice-emulator/commit/58e2f36e00805b001b0f0b01becbcad6860691d7))
* уведомление трея о новой версии и красная пульсирующая кнопка обновления ([76ea7fd](https://github.com/angellfear/alice-emulator/commit/76ea7fd8c0f51d6941090be68e05732adbf37382))


### Bug Fixes

* занятые порты — пауза в минуту и честный статус вместо петли запусков каждые 10 секунд ([b23a323](https://github.com/angellfear/alice-emulator/commit/b23a3232ce57e9d2d1bf1ce4b61b1344ac9afac4))
* ключ управления пишется в файл только после удачного bind — запуск, которому не достались порты, не затирает ключ живого держателя, и трей берёт его под опеку вместо петли дубликатов; смерть усыновлённого сервера видна в журнале трея ([8d73bce](https://github.com/angellfear/alice-emulator/commit/8d73bce9db4675c9302525aedee2a7f6e1dfd5de))
* маршрут запроса — устройство соединения (peer-IP), заявленный device_id только фолбэком; IP соединения пишут только доверенные каналы (WS-handshake, sync, get_sync_info, OTA), расхождение заявки с соединением — в журнал ([1a07a0e](https://github.com/angellfear/alice-emulator/commit/1a07a0e1a89c5fb6bbfc2be175e2e8d6ef35ded5))
* проверка обновлений ходит наверх через резолвер форвардера ([bf1ddb5](https://github.com/angellfear/alice-emulator/commit/bf1ddb5ca8569849b584215aa05f42a5e927f844))
* уведомления колонки без ответа облака не считаются промахами ([39dd9b0](https://github.com/angellfear/alice-emulator/commit/39dd9b021aca8c6bd3a805d48eee8f23b391b26a))
* хвост «null» в списке обслуживаемых доменов — make() фильтрует null/false среди детей, как el() в animations.js ([e6c43af](https://github.com/angellfear/alice-emulator/commit/e6c43affb2e1f53d827b54175ec09b6c9b02477f))

## [1.1.0](https://github.com/angellfear/alice-emulator/compare/v1.0.1...v1.1.0) (2026-11-17)


### Features

* карточка погоды на неделю (WeatherDaysRangeData), 7 дней прогноза и подписи времени в карточке часов ([a01da2f](https://github.com/angellfear/alice-emulator/commit/a01da2f1846ae5ef9766e4afd99caeebebe33edb))
* метр микрофона в голосовом стеке — уровни входа и ASR, предусиление и цель нормализации ([228e949](https://github.com/angellfear/alice-emulator/commit/228e9492d975e4b9c6d8a9a1a92ce74bef968336))
* обслуживаемые домены фронта, проверка DNS и редирект корня ([fb961a3](https://github.com/angellfear/alice-emulator/commit/fb961a32097667b39c5b4fd088e35d3c8c4adeb8))
* присмотр за речевыми серверами, сценарий «повтори» (ctx.said) и честные сбои ASR и озвучки ([c6fa18f](https://github.com/angellfear/alice-emulator/commit/c6fa18fb5c50022d5a8039391f5bc941487c3f09))
* профили выравнивания по колонкам — селектор, автопереключение и «Автонастройка» в метре ([ec08571](https://github.com/angellfear/alice-emulator/commit/ec08571dcb534180793b3928779e038de194314c))


### Bug Fixes

* GET / редиректит только браузеру оператора — корень станции и эндпоинтов прозрачен ([bea1042](https://github.com/angellfear/alice-emulator/commit/bea10423e9aa457b2ebf0dac3caf50a7c6ac7035))
* updater дозаписывает файлы, которые dulwich не перенёс при переключении тега ([a27461b](https://github.com/angellfear/alice-emulator/commit/a27461b3f8447444e84effb15499d7d2fb8ca939))
* диалог правки параметра — крестик и отмена, поля сеткой без прокруток; заголовки диалогов на мобильной в строку ([db19f65](https://github.com/angellfear/alice-emulator/commit/db19f65e9d75614a7fd862e70a10110a9368d3ce))

## [1.0.1](https://github.com/angellfear/alice-emulator/compare/v1.0.0...v1.0.1) (2026-11-16)


### Bug Fixes

* версия эмулятора из манифеста релиза, pyproject поднимает release-please ([1936750](https://github.com/angellfear/alice-emulator/commit/1936750aa6913f1b5df0628db6b7d84af2d375c1))

## [1.0.0](https://github.com/angellfear/alice-emulator/compare/v0.1.0...v1.0.0) (2026-11-16)


### ⚠ BREAKING CHANGES

* удалены встроенные плагины болталки, игр, знаний и списка покупок

### Features

* «включи музыку» на паузе продолжает трек с места ([0492053](https://github.com/angellfear/alice-emulator/commit/049205331cdcd7ed66ef14db996f1fc79f82e5e4))
* «дизлайк» — оценка трека у поставщика и переход к следующему по образцу ([54535a8](https://github.com/angellfear/alice-emulator/commit/54535a8740359883d6d0d92911dc549cd5e33c3d))
* «лайк» — оценка трека у поставщика и ответ по образцу, Яндекс Музыка ставит лайк в аккаунте ([9405920](https://github.com/angellfear/alice-emulator/commit/9405920421ff8640467bd2ec97a42126b1d4f008))
* «Обновления» — эндпойнты проверки фиксированы в коде, каталог разделён на прошивки и приложения ([0a85a5e](https://github.com/angellfear/alice-emulator/commit/0a85a5e66f3c23595776c03df635ce17a5f648db))
* ctx.provider(kind) — поставщик любого вида для сценариев расширений ([ab6000e](https://github.com/angellfear/alice-emulator/commit/ab6000eee5da85b7e3c763a0eab9921c841d9fe9))
* get_sync_info — встроенный сгенерированный конфиг для всех колонок ([d809e3c](https://github.com/angellfear/alice-emulator/commit/d809e3c07e6f164789ec5771474479a1a7a90b74))
* glagol — автовыпуск сертификата устройства и claim plt в токене ([79aaf43](https://github.com/angellfear/alice-emulator/commit/79aaf431c38a2d4d1929fc145035876258b18390))
* gproxy и отчёты AppMetrica колонки на локальном домене ([c21b01f](https://github.com/angellfear/alice-emulator/commit/c21b01f4c218f4f3e37687527fb2f5f519fe394c))
* oauth.yandex.ru и паспорт — заглушки или туннель по режиму ([4774f0c](https://github.com/angellfear/alice-emulator/commit/4774f0c18c117fda556713b25604133da9fe82f2))
* push-действия доходят и в «Прозрачно» — инъекция кадров в мостовое соединение, квитанции ExecuteDirective, честные причины no_session, модель дисплея выводится из платформы устройства ([d87ee58](https://github.com/angellfear/alice-emulator/commit/d87ee58797d465883e4ef770ef4e5f0d08b76cf4))
* push-действия с квитанцией SyncPush и «Произнести текст»; единый разбор device_id ([9577cfd](https://github.com/angellfear/alice-emulator/commit/9577cfd92bb5978d7b5668779e76d774b9eb16a8))
* Quasar — замена как состояния узла: одно, переключатель или выбор ([712ef16](https://github.com/angellfear/alice-emulator/commit/712ef16405efa6fb84776547b9d9cc7d92c7f302))
* Quasar — замены вместо слоёв: таблицы правил по шагам сборки ([16a2dd7](https://github.com/angellfear/alice-emulator/commit/16a2dd75843c1f62a46910423883086be4116d16))
* Quasar — раздел «Слои конфига» вместо «Общих конфигов устройств» ([7cd1704](https://github.com/angellfear/alice-emulator/commit/7cd1704508f1d9f0613acc7478816f6c94eed761))
* quasar /register, OTA v3 и глушители по образцу настоящего сервера ([9404fee](https://github.com/angellfear/alice-emulator/commit/9404fee429eb46f04b256a60f94f59dcf0440f3c))
* авторизация колонки всегда идёт в настоящий Яндекс ([d83ac09](https://github.com/angellfear/alice-emulator/commit/d83ac09268e769d2607d467504c2c0ffac666c9b))
* анимации — запросы файла кольца в журнале, импорт GIF с циклом и масштабом ([078f885](https://github.com/angellfear/alice-emulator/commit/078f8850668c442418a5091dfe353f955bdaeac4))
* анимации — родные форматы и хранилище проектов: парсеры и сборщики .led/.scled/BinaryAnimation, проекты по платформам в state/animations, API платформ, проектов и импорта ([a9ff2cd](https://github.com/angellfear/alice-emulator/commit/a9ff2cd9aedf6f3c0f8cc85566c40be851e8d51e))
* анимации доступны без подключённых колонок — отправка на колонку неактивна с пояснением; переключатель темы (светлая/тёмная/авто) в шапке и настройках, выбор сохраняется ([145090d](https://github.com/angellfear/alice-emulator/commit/145090dba5d354b6c8badb5cca380ccb2fc4fc8f))
* блок умного дома в шторке колонки — карточка set_upper_shutter по реестру ([e169c67](https://github.com/angellfear/alice-emulator/commit/e169c672c219daa95a02bfcb0f7239b1633daba0))
* болталка и знания — встроенные плагины, знания от поставщика ([3afdfa1](https://github.com/angellfear/alice-emulator/commit/3afdfa1fdc5f25fb098dd5a41e8d3f78814b15a4))
* видео — поставщик «каталог ссылок» в настройках плагина, выдача open_search и запуск по номеру через play_web_video_directive ([e564bf5](https://github.com/angellfear/alice-emulator/commit/e564bf588ecd5e8db9e2f12f356e573bfb4be9f4))
* возможности колонки из её объявления; пуш умного дома только колонкам с LocalIoT ([ccbcdc7](https://github.com/angellfear/alice-emulator/commit/ccbcdc7cd8e7cfbc509894b52af7794b63d690e8))
* встроенный поставщик видео YouTube — поиск через yt-dlp, запуск касанием карточки выдачи ([beffe43](https://github.com/angellfear/alice-emulator/commit/beffe433a90f772bc254e46b76104ee130d164a2))
* встроенный поставщик погоды «Яндекс Погода» — API v2 с ключом, ответ в форме Open-Meteo ([3b76edd](https://github.com/angellfear/alice-emulator/commit/3b76edd1f71746f03032561b717a6f2b01a558e3))
* вход в аккаунт Spotify из панели (Authorization Code + PKCE через authlib) ([b3d14a4](https://github.com/angellfear/alice-emulator/commit/b3d14a480eac6b3c7850775168a6a8acb2282523))
* вход в модель по подписке кодом устройства из панели ([aff1dbe](https://github.com/angellfear/alice-emulator/commit/aff1dbece033a33a9b535d42d8617c536cad32e4))
* вход в Яндекс-аккаунт — отдельная сессия у каждого пользователя ([da8329c](https://github.com/angellfear/alice-emulator/commit/da8329c5c8f190150f76f2d1f6406eac7b3f319b))
* галочка «Знаки и числа словами» в карточке TTS — числа и знаки перед синтезом произносятся словами, текст карточки не меняется ([d57dc08](https://github.com/angellfear/alice-emulator/commit/d57dc08508964ef60892ba1c21eb712151850564))
* голос в «Эмуляции» и «Вместе» через ws://alica.lan ([11689aa](https://github.com/angellfear/alice-emulator/commit/11689aadf781a60e9f7cd769db6c40f00017660e))
* директивы таймеров, будильника и перемотки, recoverCommit плеера, продолжение сессии и Alice Pro ([f053b8a](https://github.com/angellfear/alice-emulator/commit/f053b8a1d552becb3ba0bb441f2597bec4912947))
* заглушка oauth/passport отдаёт настоящий uid привязанного аккаунта ([fdf5477](https://github.com/angellfear/alice-emulator/commit/fdf5477dd7dd155ace451e8a4ebf22c09562ac96))
* игры — встроенный плагин ([8b0e434](https://github.com/angellfear/alice-emulator/commit/8b0e434410796070430c9ec977fa0b0ed96f1df3))
* карточка ответа агента — шаблон agent_answer с прокруткой, картинкой и кнопками ([39aadda](https://github.com/angellfear/alice-emulator/commit/39aadda7ddd8e5a2309862b112b2c912ce33f0ca))
* карточка погоды как у настоящего сервера — divui_show_view с галереей часов, анимация и речь по образцам журнала ([e414120](https://github.com/angellfear/alice-emulator/commit/e4141208e12a20b433b9498917f0758e365fd542))
* категория расширения в манифесте; Home Assistant и список покупок — «Дом» ([3a8ea6b](https://github.com/angellfear/alice-emulator/commit/3a8ea6b1f055900120382d01f3cba39c42a30206))
* кнопки «плей», «далее», «назад» виджета музыки — ответы голосовых команд плеера ([762690c](https://github.com/angellfear/alice-emulator/commit/762690cb40eb3dd57282b73a9b09f4e672e14160))
* колонки пользователя в шторке — плитки в сети и не в сети с кнопкой звонка ([bc45c57](https://github.com/angellfear/alice-emulator/commit/bc45c57bc17401b0679437ccae779e61742a3e00))
* локальный push-канал «Эмуляции», заставки главного экрана и защита от нового поколения конфига Яндекса ([d92ffb3](https://github.com/angellfear/alice-emulator/commit/d92ffb359cbff1acef2e412b8c43dbd5033e3d90))
* локальный домен принимает регистрацию ATS и отчёты AppMetrica независимо от Host ([bccfdeb](https://github.com/angellfear/alice-emulator/commit/bccfdeb84b083add052f23c5efbe362d7c12fde6))
* локальный домен сервера и список доменов для сертификата ([f04aaf9](https://github.com/angellfear/alice-emulator/commit/f04aaf9905c99b014dd98a1e7c2a13d73b8b4e15))
* миграции схем SQLite на Alembic — ветка на базу, копия перед обновлением, откат при сбое ([5d117a0](https://github.com/angellfear/alice-emulator/commit/5d117a0d4a6eeb9c40e70f7a910a68897bb14e9a))
* модель ChatGPT по подписке — адаптер chatgpt через LiteLLM, вход по коду устройства ([13bfbfd](https://github.com/angellfear/alice-emulator/commit/13bfbfd2e58009372803fdb18e18ae0910b71952))
* модель Claude по подписке — адаптер claude через Claude Agent SDK, вызовы инструментов через defer ([c4d5ce4](https://github.com/angellfear/alice-emulator/commit/c4d5ce4161f63d2a999353d919644205cf5a2841))
* навигация экрана голосом, «открой будильник» и «открой часы» как у настоящего сервера, запуск установленного приложения по пакету ([4b7fe92](https://github.com/angellfear/alice-emulator/commit/4b7fe9298638bce821488a11b49b8fd7fe889e84))
* нормализация громкости звука колонки перед потоковым распознаванием, поле «Нормализация громкости» в настройках ASR ([b9fce03](https://github.com/angellfear/alice-emulator/commit/b9fce037a3e172f06027428e4a4220438b58a5bb))
* опрос состояния колонки через SyncPush и поля MatchedUser ([4dfa304](https://github.com/angellfear/alice-emulator/commit/4dfa30417afc992b5fc971f5282ea9fadce86959))
* отдельный лимит записей журнала для результатов распознавания речи, поле в «Дополнительно → Сервер» ([ec0f131](https://github.com/angellfear/alice-emulator/commit/ec0f131b574d3fee3ca676da523fd426db6c6a7a))
* очередь музыки переживает перезапуск сервера, кеш ссылки потока и предзагрузка соседних треков — кнопки виджета и плеера отвечают без задержки ([77ce448](https://github.com/angellfear/alice-emulator/commit/77ce448d5396e6ce48a9afbeda758e8b7b4e7a08))
* падежи названий в закрытых списках фраз — pymorphy3 ([d4fb4b6](https://github.com/angellfear/alice-emulator/commit/d4fb4b65a78a3cf465ba2fa8ffd66fd32325a30b))
* паузы эмуляции потока и выравнивание уровня — в настройках распознавания ([45d7d39](https://github.com/angellfear/alice-emulator/commit/45d7d397f9bc7a80c4404bb7b73d924da504fed2))
* первичный конфигуратор — вход в аккаунт Яндекса и импорт обязательных параметров ([8631d82](https://github.com/angellfear/alice-emulator/commit/8631d82fe8d22af7d3d3cd23ca3667f9d5ae1354))
* плагин Home Assistant — устройства умного дома по настоящему WebSocket API: снимки и дельты subscribe_entities, комнаты из реестров, родные сервисы доменов; SDK 2.8.0 — extension_runtime для фоновых задач расширений ([4112f3a](https://github.com/angellfear/alice-emulator/commit/4112f3a60b33f7ed6d88a1948174b6af201b07a7))
* плитки датчиков, термостата и пылесоса со значением в шторке колонки ([f023391](https://github.com/angellfear/alice-emulator/commit/f023391d4b9a332a3341216280189256da57ab2a))
* погода и новости — фразы от плагинов, реестр видов из объявлений ([d847c3c](https://github.com/angellfear/alice-emulator/commit/d847c3c19125bc4571b25410e729306e338dcae3))
* после действия карточки умного дома колонке уходят четыре Push как у настоящего сервера; документация открытия приложений и звонка ([73a8b37](https://github.com/angellfear/alice-emulator/commit/73a8b3734eb20edc7bf5877b2ff68e462c86f2b9))
* поставщики данных и справочник фраз от плагинов ([846a522](https://github.com/angellfear/alice-emulator/commit/846a522d3f1a1c131a55985cc0d05ea6049c1ab4))
* пуш-канал колонки на локальном домене — адрес в get_sync_info и мост к push.yandex.ru ([3b4bd1d](https://github.com/angellfear/alice-emulator/commit/3b4bd1dc17e37b87769b8bc27105034321b45db9))
* раздел «Анимации» по платформам — редактор, предпросмотр, каталог проектов, импорт .led/.scled, отправка часов Мини 2 и матрицы Станции Макс; парсеры формата прошивки, инструмент добычи файлов с колонки ([07f6900](https://github.com/angellfear/alice-emulator/commit/07f6900cd9ac0f1010dd59aef82d47d48e07c6cd))
* раздел «Шаблоны» — редактор шаблонов divui_show_view и draw_animation_directive, предпросмотр DivKit и отправка на колонку; карточки открытия приложения и анимация паузы собираются из реестра ([1e7cdcf](https://github.com/angellfear/alice-emulator/commit/1e7cdcf37fe50cfb97115ee8a2eb07ba45342c50))
* редактор шаблонов divui — рабочее превью DivKit, понятное редактирование, короткие названия карточек ([4a27be2](https://github.com/angellfear/alice-emulator/commit/4a27be209e27671532aa753533379a9d2cfc590b))
* реестр умного дома — устройства расширений, директивы iot колонке, действия карточек и вкладка просмотра ([130d85a](https://github.com/angellfear/alice-emulator/commit/130d85a74fcf5944efa494728b792234e5e78add))
* режимы вывода ответа — озвучка и карточка с текстом ([1504009](https://github.com/angellfear/alice-emulator/commit/1504009dded3f4450cf53485942edd76bb06d1ff))
* свет — встроенный плагин Home Assistant с лампами из HA ([c42bb64](https://github.com/angellfear/alice-emulator/commit/c42bb647a7cbd905cdbabf3a955c33c67679670e))
* слои Quasar-конфига — поставляемые замены в пакете, правки в state, пути JSON Pointer ([262bf27](https://github.com/angellfear/alice-emulator/commit/262bf272f37d4d260eef3fab1d8b78f108dc641e))
* смена голосового движка останавливает прежние процессы и показывает ход в окне, блок «Установлено локально» с очисткой; установка GigaAM/Parakeet под CUDA ставит нужную сборку и проверяет её в окружении движка ([89b517b](https://github.com/angellfear/alice-emulator/commit/89b517bb00be05f4be159c5e2833ed9085bf98d2))
* список покупок — встроенный плагин ([9dfa76e](https://github.com/angellfear/alice-emulator/commit/9dfa76e40f86b0e651572b9c7bf05e055305e157))
* список приложений колонки — ручной список, «какие приложения установлены», запуск ютуба по образцу ([d2b3df9](https://github.com/angellfear/alice-emulator/commit/d2b3df917d995b1ad782829774119c5a0452bb5a))
* список установленных приложений колонка сообщает сама — берётся из состояния запроса по серийнику ([c615b52](https://github.com/angellfear/alice-emulator/commit/c615b525726ee0e00f3b503cb80d89f314f664b0))
* ссылки потока Яндекс.Музыки сохраняются в хранилище со временем получения и отбрасываются по TTL — после перезапуска свежая ссылка работает сразу ([39efe7f](https://github.com/angellfear/alice-emulator/commit/39efe7f5754bf08a457c47fa98ec5f64f1a7f52e))
* стриминговый ответ модели через LiteLLM — первая фраза озвучивается до конца ответа ([7942eca](https://github.com/angellfear/alice-emulator/commit/7942ecae328c3d8f4422c3e1b32590d49b1f93b4))
* сценарии по записи с колонки — перемотка без направления, повтор, «что играет», массовая отмена будильников и таймеров, открытие Браузера и Настроек ([a575bba](https://github.com/angellfear/alice-emulator/commit/a575bba223ba49a1e4d8e12039f254f46b8f098c))
* сценарий «главный экран» — go_home по образцу, пустой Payload уходит на провод ([c2ae65b](https://github.com/angellfear/alice-emulator/commit/c2ae65b222be77ad83ddf584a8837db80c719f01))
* число записей журнала на пару «устройство + сообщение» — настройка (по умолчанию 200), поле в «Дополнительно → Сервер» ([b5bdb49](https://github.com/angellfear/alice-emulator/commit/b5bdb49a9f2e901a466e3a2634ade9f81e6ab4d5))
* шаблон skill_card — экран навыка Диалогов по образцу настоящего сервера ([efc15ea](https://github.com/angellfear/alice-emulator/commit/efc15ea449c740ea78c6f742415bcd88be79465d))
* шаблоны сценариев на Jinja2 — песочница, строгое подмножество {{путь|фильтр(арг)}} ([ae7e14d](https://github.com/angellfear/alice-emulator/commit/ae7e14d93c225fe89857e6b7a720b0858b4be6e4))
* эмуляция потокового распознавания и выравнивание уровня микрофона ([0ceb50d](https://github.com/angellfear/alice-emulator/commit/0ceb50df9a8d0cd829e26d1cfb62906f0bbe9dce))
* Яндекс.Музыка получает токен из аккаунта владельца колонки ([5007b1b](https://github.com/angellfear/alice-emulator/commit/5007b1b49cd286a595cafa2e4b902e6c269b426c))


### Bug Fixes

* «включи X» играет лучший результат поиска Яндекс.Музыки ([4714065](https://github.com/angellfear/alice-emulator/commit/4714065a3da4a5dbbb57802fa9de00efe5195e38))
* «включи музыку» без запроса — вопрос поставщика слушает ответ ([9cdd255](https://github.com/angellfear/alice-emulator/commit/9cdd2554d48a522ac101a500bc51f9cd117ca46c))
* «включи свет» берёт комнату колонки из кабинета и спрашивает один раз со слушанием; «включи музыку» запускает плейлист по умолчанию, очередь плеера — полный список вместо двух треков ([2f73668](https://github.com/angellfear/alice-emulator/commit/2f736685de3f944aa9c1662fd8d6366675e63041))
* «дальше», «предыдущий», «продолжи» в плеере; подтверждение старта трека — тихо ([41761a2](https://github.com/angellfear/alice-emulator/commit/41761a23730446798f7015e985a8b7f34dec6396))
* «ё» в шаблонах триггеров приводится к «е», как во фразе ([acb52dd](https://github.com/angellfear/alice-emulator/commit/acb52ddc17e7442e31b0db328b7f2ce3a577a44e))
* «Напрямую» в «Эмуляции» и «Вместе» получает локальные адреса пуш-канала, uniproxy и gproxy ([d9de98f](https://github.com/angellfear/alice-emulator/commit/d9de98f2903e7841a8e85b4af9d71953a3429d8c))
* «погода в москве на завтра» — слова времени не входят в название города ([ae2aa47](https://github.com/angellfear/alice-emulator/commit/ae2aa4724721c2414beb8c0dc9d484b92d11bd0a))
* **build:** сборка включает все файлы данных пакета и не включает server_emulator/state ([a964836](https://github.com/angellfear/alice-emulator/commit/a96483608143aae21612f539a7cacba5c34e5366))
* get_sync_info — платформа базы из запроса колонки, Timings на кадрах ([ae1cf88](https://github.com/angellfear/alice-emulator/commit/ae1cf88294061f09978ff111e867fcb03a78dd97))
* GIF LED-экрана — кадр проекта повторами по 20 мс, шаг экрана постоянный ([ea61834](https://github.com/angellfear/alice-emulator/commit/ea6183468bb854b4e280f6d2a1fe664f99a92eef))
* install.bat и start.bat хранятся с CRLF - ZIP с GitHub ломал установку ([001ce95](https://github.com/angellfear/alice-emulator/commit/001ce95ba1d29ff92574c0e130a79c19f5948266))
* install.bat ставит свой Python при неподходящем в PATH и показывает прогресс ([4c4132b](https://github.com/angellfear/alice-emulator/commit/4c4132b605c800fa33d8d02f654dd26fb6e5c0dc))
* push_update_config обычным Push по образцу, отправка при сохранении конфига ([d5cb4ac](https://github.com/angellfear/alice-emulator/commit/d5cb4ace060aea443e86638e11324bb8b8c674a7))
* Sherpa-ONNX T-one на CUDA ставит сборку под CUDA 12/cuDNN 9 и подключает нужные библиотеки NVIDIA перед запуском; папка голосовых пакетов настраивается в «Сервере» (по умолчанию — внутри проекта) ([71402d9](https://github.com/angellfear/alice-emulator/commit/71402d900bea0636520b61196b7a0d586e8fef4e))
* uid в ответах OAuth-заглушки отдаётся строкой — SDK паспорта колонки не разбирает его ([7ddbed4](https://github.com/angellfear/alice-emulator/commit/7ddbed4d3716d7b53a60b96a6840f62a7abdaabf))
* адаптер Anthropic не шлёт temperature моделям Claude 5.5 и отличает токен подписки от API-ключа ([100c774](https://github.com/angellfear/alice-emulator/commit/100c774720d90577475f6c5d5f7739265641cebf))
* будильник без глагола — только шаблоном целиком; «через N минут» от текущего времени ([18dbfb3](https://github.com/angellfear/alice-emulator/commit/18dbfb3c13c52bb853e4b93725f6c025aa261bba))
* в ASR идёт последний логический Ogg-поток канала колонки — слово активации не попадает в текст обрывками; нормализация громкости по умолчанию выключена ([787066b](https://github.com/angellfear/alice-emulator/commit/787066b55426fd857014d7accdd08d91796997da))
* ветер Open-Meteo запрашивается в м/с — речь говорит «м/с», а по умолчанию приходили км/ч ([479fc6c](https://github.com/angellfear/alice-emulator/commit/479fc6cde2b43f9a063346cadc3bbda4dd1cd534))
* виджет погоды передаёт плагину координаты дома ([72dcf09](https://github.com/angellfear/alice-emulator/commit/72dcf0935d50ed7b3ace8115bf644411dfc0aba9))
* виджет погоды у плеера отвечает кешем без ожидания сети — медленный ответ на get_informers обрывался реконнектом станции, и виджет оставался пустым до случайного повтора запроса ([1959f92](https://github.com/angellfear/alice-emulator/commit/1959f924a6269d7017221db575e911108fb7c5c4))
* встроенный шаблон chiron несёт видеостикеры («стол») и журнал редких событий интонационных споттеров — реальный сервер отдаёт их в get_sync_info, шаблон старого поколения их не нёс ([631a2ac](https://github.com/angellfear/alice-emulator/commit/631a2aca27fbc812b43068f175c65332c5e7493c))
* геокодирование погоды ограничено общим таймаутом вместо 10 с сокета; прогрев словарных форм числительных для таймера/будильника не держит цикл событий — выполняется в потоке ([7e51872](https://github.com/angellfear/alice-emulator/commit/7e518728b13f3aa0afc340cf858756ced9af5482))
* голосовой стек — журнал пакета только при сбое и быстрые пробы статуса ([8316235](https://github.com/angellfear/alice-emulator/commit/831623509d9bbdff9ff15601db464b49dca31720))
* громкость по шкале 0–10, как у настоящей колонки ([8b7a19d](https://github.com/angellfear/alice-emulator/commit/8b7a19df2db4f0ac4cd841eea84158f20af26121))
* данные сценария (ctx.data) хранятся по id сценария ([123a171](https://github.com/angellfear/alice-emulator/commit/123a17121a36891778116a30a070c55b0520025a))
* держатель умения в set_iot_user_info несёт CapabilityType вместе с RawCapability — без него колонка строит одинаковый UnknownCapabilityType-идентификатор для всех умений устройства и отвергает весь набор (UNIQUE constraint), поэтому шторка умного дома оставалась пустой ([bf160b6](https://github.com/angellfear/alice-emulator/commit/bf160b6fc072895cfc2fe77f7b7a99b49b38e2b3))
* запись состояния доходит из любого потока, 429 моста к Яндексу ждёт перед повтором, журнал не шумит повторами — конфиг Яндекса, туннели музыки и неудачная проверка обновлений пишутся не чаще раза в сутки/на событие ([55e4ec0](https://github.com/angellfear/alice-emulator/commit/55e4ec00d97d6c9792f4c1b37c0924c6dd7b36c9))
* захват OAuth для Яндекс Музыки принимает токены любого формата ([250f642](https://github.com/angellfear/alice-emulator/commit/250f64252db5242c641c4b2c31b756cd81daff5c))
* карточки голосового стека появляются сразу при открытии вкладки ([b08973d](https://github.com/angellfear/alice-emulator/commit/b08973df80856182135739366a01b3c4d6b49cc8))
* каталог кольца отдаёт meta.txt со списком файлов, как S3 настоящего сервера ([777ad15](https://github.com/angellfear/alice-emulator/commit/777ad15fe30799edd87a3ec5de84122906ed3f5a))
* каталог приложений — versionCode загруженного APK только из файла ([9de02ad](https://github.com/angellfear/alice-emulator/commit/9de02adf1975ca20a44ee712d5a592223460cd04))
* каталог приложений — ссылки на иконки и APK по https ([acffea3](https://github.com/angellfear/alice-emulator/commit/acffea33ff929dc3bb0acedffebb1c7b29011249))
* кино, сериалы и жанры не уходят в музыку — отсечка по нормальной форме слова ([c6e7fa3](https://github.com/angellfear/alice-emulator/commit/c6e7fa3b1547b6a1578fbc800f42b3bdbdd26fb7))
* кнопки «плей», «далее», «назад» экрана плеера — кадр из PayloadRaw, ответы как у виджета ([d076161](https://github.com/angellfear/alice-emulator/commit/d076161a99b404f6b5573ac961af3fc2ccb40651))
* комнаты Home Assistant берутся WS-командами реестров — REST /api/config/* на новых версиях HA отвечает 404, устройства без комнат не попадали в шторку ([9eec22c](https://github.com/angellfear/alice-emulator/commit/9eec22ca08f4d86033bf3e2089e526715614fb1e))
* лимит задержки кадра в редакторе анимаций совпадает с хранилищем — кольцо/панель/окно/матрица до 600000 мс, часы Мини 2 остаются в пределах бинарника ([280d951](https://github.com/angellfear/alice-emulator/commit/280d951ec5c3ce5891235eb00b154af38942c1f1))
* мост WS не передаёт зарезервированные close-коды колонке ([38a7197](https://github.com/angellfear/alice-emulator/commit/38a7197fa6ad93c143dce850149b5b64132638cc))
* мост в «Прозрачно» переводит запросы колонки на локальный домен (голосовой канал alica.lan) в настоящий хост uniproxy вместо похода во внешний DNS; «Вместе» получает тот же перевод ([4c93891](https://github.com/angellfear/alice-emulator/commit/4c93891b85e0659994f953300ce743946e1ef851))
* новый Ogg-поток в канале колонки (слово активации, затем реплика) декодируется подряд; ошибки обработчика сообщений колонки пишутся в журнал сервера ([68bdd07](https://github.com/angellfear/alice-emulator/commit/68bdd076d9b70a4610787949b19bb13019ad4a96))
* новый Ogg-поток в канале колонки отбрасывает недособранный пакет прежнего ([e669c6a](https://github.com/angellfear/alice-emulator/commit/e669c6afa4610beb57f1ae17d4dd6ed6df4ee9bf))
* обработчик действий умного дома снимается из реестра AAPI при остановке и удалении последнего владельца ([9983cc3](https://github.com/angellfear/alice-emulator/commit/9983cc3e4f3bd9e27dad3baea25d97458c6bd77b))
* озвучка знаков и чисел — градус, единицы, валюты, диапазоны, время; склонение через pymorphy3, таблица знаков дополнена ([9f7854c](https://github.com/angellfear/alice-emulator/commit/9f7854c9ee98560b21acebf2ef9f1c50eab46979))
* остановка и перезапуск сервера закрывают всё сразу ([7d21c6a](https://github.com/angellfear/alice-emulator/commit/7d21c6a0fc66efdf77dad73a2909d985bf758214))
* остановка фронта не ждёт открытых соединений ([b10eefd](https://github.com/angellfear/alice-emulator/commit/b10eefdc2a8cad83366176b64b5ac665bab7752d))
* ответ колонки не ждёт холодный синтез и медленную погоду — прогрев TTS до открытия порта, резерв погоды стартует параллельно; тайминг этапов каждой реплики пишется в журнал ([52714e4](https://github.com/angellfear/alice-emulator/commit/52714e43fc47283800f553e2c988ce376b891a0b))
* ответ на уточнение голосом доходит до сценария; вопрос музыки — «Что включить?» ([81ac98f](https://github.com/angellfear/alice-emulator/commit/81ac98fa20a23bfa786c238b78a60e61c92f7178))
* ошибка провайдера в стриме приходит сразу — цепочка разбора litellm прогревается при старте адаптера, тест ограничивает задержку ([b6eb279](https://github.com/angellfear/alice-emulator/commit/b6eb2790bea3129144a8ba185272c6691511f234))
* погода по названному городу — геокодер Open-Meteo на своём хосте, прогноз города с резервом met.no ([fe6b511](https://github.com/angellfear/alice-emulator/commit/fe6b5117448e6672535ab678910957af7b9a5867))
* подстановки шаблонов экрана экранируются по правилам JSON, {{имя|url}} — значение в URL-кодировке ([f519093](https://github.com/angellfear/alice-emulator/commit/f519093eb5320dd2cd33dd216c7653f4e24ed8c2))
* позицию очереди музыки двигает только подтверждённый старт трека, добор ссылки потока ограничен по времени, кадр continue_session несёт Header ([8224db1](https://github.com/angellfear/alice-emulator/commit/8224db125e2ec4b482151f69c085e55b8d3ad603))
* поиск и ссылки Яндекс Музыки по настоящему формату API ([28147c6](https://github.com/angellfear/alice-emulator/commit/28147c60c8fcfe631497ed27dce296723cd5a875))
* предпросмотр шаблонов divui показывает карточку целиком — канва по фактической высоте карточки, редактор без прокрутки ни на одном размере окна ([8ee7d30](https://github.com/angellfear/alice-emulator/commit/8ee7d305b2330360007dbc9f3f5c3858de9b72ea))
* предпросмотр шаблонов divui рисует карточку ([549f468](https://github.com/angellfear/alice-emulator/commit/549f468537ceac4879df67fc1aeda68b69da1128))
* проверка CUDA при установке речевых пакетов тестировала только самый маленький .onnx ([2e97f1c](https://github.com/angellfear/alice-emulator/commit/2e97f1c8b02ab81bc56508a6ecb56b3b9f36f726))
* раздел сценариев из одних расширений показан включённым ([a68f482](https://github.com/angellfear/alice-emulator/commit/a68f4822291151b60df341fbaaa2c40ffd2e87ba))
* ранний звук после слова активации доходит до ASR, ведущее «алиса» снимается из распознанной фразы ([be3cab8](https://github.com/angellfear/alice-emulator/commit/be3cab8f3742238665fa2311d1b15a7356eb7700))
* речь колонки распознаётся непотоковым STT ([12b6461](https://github.com/angellfear/alice-emulator/commit/12b646116cd73c2e6603e4be77faa46aa4d652c3))
* сбой сценария — короткая фраза без трассировки; «таймер на паузе»; «громкость» без числа уступает ([9234411](https://github.com/angellfear/alice-emulator/commit/9234411ab302639c6233b5320dfac2eca5fbf99b))
* секреты настроек расширений не отдаются в API ([5d6c0ba](https://github.com/angellfear/alice-emulator/commit/5d6c0ba983aa97776318aaebf925eaf2b1304045))
* список ламп Home Assistant обновляется и включает фразы света ([2091cb2](https://github.com/angellfear/alice-emulator/commit/2091cb2b61f495cfda76031648d1dd91b0d87138))
* точка в конце распознанной фразы не становится запросом музыки ([3f53d93](https://github.com/angellfear/alice-emulator/commit/3f53d9378b814a97a6bb62c3254360b9295e6e7f))
* убрана вводная подпись раздела «Анимации» ([896741b](https://github.com/angellfear/alice-emulator/commit/896741b815e96f7f40fd68571eb87cc5564b7715))
* удаление расширения убирает его устройства и комнаты из реестра умного дома ([a3198f9](https://github.com/angellfear/alice-emulator/commit/a3198f9aa98bf3da66eb5cff71f22c6cd32da85b))
* умения умного дома уходят колонке типизированным RawCapability (TOnOff/TLevel/TBattery с инстансом и Meta) вместо голого CapabilityType; комнаты несут HouseholdId — по образцу настоящего сервера ([1c3cb07](https://github.com/angellfear/alice-emulator/commit/1c3cb07ef8aa731fcba5bd0528a7e10ee4c029b0))
* устройства Home Assistant без комнаты попадают в псевдокомнату «Не назначено» вместо исчезновения из шторки ([3965916](https://github.com/angellfear/alice-emulator/commit/396591642b0d15774a602170881cacc9f0f35c6c))
* файл кольца для draw_animation_directive в форме файла S3 — кадры RRGGBB без name/loop ([e352b0e](https://github.com/angellfear/alice-emulator/commit/e352b0e5b83a5923cfa90971cbc60922f7823ea7))
* файл кольца Станции Макс в каталоге S3 называется …_oknix.led — иначе загрузчик прошивки его не разбирает ([e09ec0b](https://github.com/angellfear/alice-emulator/commit/e09ec0b423438ab503f3e8edc30b690c88b4feaa))
* фронтальный дисплей Макса монохромный — редактор и импорт GIF дают только градации белого вместо RGB ([1e3d443](https://github.com/angellfear/alice-emulator/commit/1e3d443c6764c3dd0695bb5ec92d563258252f17))
* фронтальный дисплей проигрывается на колонке, редактор — вкл/выкл пикселей без яркости ([c9a88dc](https://github.com/angellfear/alice-emulator/commit/c9a88dc5bc5fdb9d6851d3d34fadce9f545d2b07))
* эмуляция потока распознаёт фразу целиком, а не сегменты между паузами ([aecacd4](https://github.com/angellfear/alice-emulator/commit/aecacd4f677fb301d528bfea7ae12120b0ff5e60))
* Яндекс Музыка отдаёт колонке адрес потока после перенаправления 308 ([cea2c4d](https://github.com/angellfear/alice-emulator/commit/cea2c4d14a0379e794c983d96fd459e7e250a091))


### Performance Improvements

* кеш py-сценариев по содержимому файла ([609cec3](https://github.com/angellfear/alice-emulator/commit/609cec39b9dae64bca0ce0b449e8e64b76a987f9))
* распознавание заканчивает фразу через 1,2 с тишины ([3d4dc78](https://github.com/angellfear/alice-emulator/commit/3d4dc788df585f19fa1d05214c8e92155f5861de))


### Code Refactoring

* удалены встроенные плагины болталки, игр, знаний и списка покупок ([c02a982](https://github.com/angellfear/alice-emulator/commit/c02a98289979b901d691f15dfd16607b740f83d8))

## Changelog

Все заметные изменения эмулятора документируются в этом файле.
Ведение — release-please по Conventional Commits (`feat`, `fix`, `refactor`, …);
версии — semver-теги `vX.Y.Z` и GitHub Releases с заметками.
