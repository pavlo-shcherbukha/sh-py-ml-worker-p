# Контейнеризований worker  для обробки відеофайлів

Викоистовується для оброки video-файлів та їх фреймів за допомогою  бібліотек opencv  та аналіз об'єктів на фреймах за допомогою нейромережі ultralitiks  Yolo-8

Контейенр передбчається викристовувати на serverless платформі  **Azure Container Apps**

Вткористання  цього сервісу пов'язано з тим, що на  server less Durable Function не можливо встановити відповідні пакети. Відподвіні пакети ultralitiks та open-cv навіть не хочуть розгортатися як durable function. А якщо бути точнішим, вони починають розгортатися,але не можуть зрозуміти на якій платформі вони розгортаються і процес розгортання закінчуєьться дивною помилкою. 
Але оркестрацію цього worker  все ж таки сподіваюся зробити на azure server less durable funcitons.  Тобто сподіваюся побуду вати event based flow  де оркестратором буде виступати azure durable function.  

## Корисна документацція

- [Azure Container Apps overview](https://learn.microsoft.com/en-us/azure/container-apps/overview)

- [Introduction to Azure Container Registry](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-intro)


- [All compute services ](https://learn.microsoft.com/en-us/azure/architecture/guide/technology-choices/compute-decision-tree?toc=%2Fazure%2Fapp-service%2Ftoc.json&bc=%2Fazure%2Fapp-service%2Fbreadcrumb%2Ftoc.json)



- [Quickstart: Azure Queue Storage client library for Python](https://learn.microsoft.com/uk-ua/azure/storage/queues/storage-quickstart-queues-python?tabs=passwordless%2Croles-azure-portal%2Cenvironment-variable-windows%2Csign-in-azure-cli#receive-messages-from-a-queue)


[Azure Queue Storage client library: Code examples](https://learn.microsoft.com/uk-ua/azure/storage/queues/storage-quickstart-queues-python?tabs=passwordless%2Croles-azure-portal%2Cenvironment-variable-windows%2Csign-in-azure-cli#code-examples)


- [Quickstart: Azure Blob Storage client library for Python](https://learn.microsoft.com/en-us/azure/storage/blobs/storage-quickstart-blobs-python?tabs=managed-identity%2Croles-azure-portal%2Csign-in-azure-cli&pivots=blob-storage-quickstart-scratch)



- [Тестування Azure Durable Functions: Jupyter vs. VS Code](https://gemini.google.com/share/0f7b599b0f19)
- [Розпізнавання цифрових індикаторів на фотопше](https://gemini.google.com/share/88d727d92e73)


## Опис архітектури worker

Компонентна архітектура додатку показана на [pic-01](#pic-01).

<kbd><img src="doc/pic-01.png" /></kbd>
<p style="text-align: center;"><a name="pic-01">pic-01</a></p>

Додаток побудований у вигляді контейнеру, що  розміщується в azure container registry  та запускається на безсерверній платфомі azure Container instance. Додаток отримує  запити на обробку відеофайлів через чергу Storage Queue. прочитавши повідомлення контейнер завантажує собі на файлову систему відеофайл та по пофреймово (зараз для швидкості обробки налаштовано, що обробляти кожний 5-ий фрайм) пропускає фрейми чере малу модель YOLO8 для детекції об'єктів, що виявлені на фраймі. Детектуватися можуть: люди, машини, собаки, коти. У випадку детекції цей фрейм зберігається в іншому контейнері цього ж Blob Storage у віртуальній папці, що співпадає з назвою відеофайлу.
Коли весь відеофай обробено, і чергу Storage Queue для відовіденй, про обробку відеофайлів публікується повідомлення, що обробка файла завершена.
Таким чином, зовнішня система, що оркеструє обробку отримає повідомлення, що обробка закінчена і виконає відповідні дії.
Під  зовнішньою системою-оркестратором  передбачається azure server less durable function.  
Так як взаємодія відбувається через  azure  об'єкти, що пов'язані зі Storage Account  то використовується одне підключення до Storage Account  а назви контейнерів  для файлів та черг налаштовуються в env -  змінних 

## Налаштування env змінних

Змінні що відповідають за підключеня до компонентів azure або його локальних емуляторів:

- Q_SRVC_CONNECT: відповідає за підключення до Storage account 
- Q_TO_PROCESS: назва черги, в яку публікуються запити на обробку відео файла
- Q_PROCESSED: назва черги в яку публікується результат обробки відеофайла
- CONTAINER_VIDEO: Назва контейнеру, де заберігаються відео файли
- CONTAINER_DETECTED_IMG: Назва контейнеру, де зберігаються зображення з результатами відеодетекції

Змінні конфігурації моделі YOLO

- YOLO_CONFIDENCE=0.45
- YOLO_IOU_THRESHOLD=0.35

Службові змінні
- APP_LOG_LEVEL=INFO - рівень логування

## Налаштування додатка для запуску локально

Запустити worker прямо на рочоцій стації в режимі debug  можна через Visual Studio debugger,  вибравши опцію **Python: img_runner.py**. При цьому на локальній стації треба запустити локальний емулятор azure blob storage: "azurite". Рядко підключення налаштовано саме на локальний емулятор. А він завжди  один і той же. Якщо вирішили запустити контейнеризовану локальну версію azurite,  то запустити його можна командою:

```
docker container start azurite-container 

```


## Налаштування додатку для запуску в контейнері локально

Запукс в контейнері відбувається за допомогою docker compose. Файл compose [docker-compose.yml](./docker-compose.yml).
Тут використовується docker версія azurite. А ось образ додатку worker-а збирається в 2 етапи, то що пакети для обробки відео та ultralitic YOLO встановлюються дуже довго.
Так на першому етапі збирається базовий образ з усіма "важкими" пакетами і оновленнями  os контейенра і з відповідною послідовністю. Збірка образа описана в [Dockerfile.base.dockerfile](./Dockerfile.base.dockerfile)
Збірка базового образу виконується один раз за допомогою команди:

```bash
docker build -t shimg-yolo-base:latest -f Dockerfile.base.dockerfile .

```

Образ додатку будується уже набагато швидше, тому що на нього треба скопіювати тільки програмний код додатка. Збірка контейнера описана в файлі [Dockerfile](./Dockerfile). Збірка прикладного контейнера виконується командою:

```bash
docker build -t shimg-container:latest -f Dockerfile .
```

Але треба мати на уващі, що для docker composer ця збірка буде виконана автомтично. А от коли збирамо додатко для azure чи docker hub - то ця команда буде потрібною.

При запуску composer  потрібно налаштувати файл env-змінних [app.env](./app.env):

```text
# Параметри підключення до Azure
# Увага: У продакшні це має бути Секрет (Azure Key Vaul localhost->azurite
Q_SRVC_CONNECT=AccountName=devstoreaccount1;AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;DefaultEndpointsProtocol=http;BlobEndpoint=http://azurite:10000/devstoreaccount1;QueueEndpoint=http://azurite:10001/devstoreaccount1;TableEndpoint=http://azurite:10002/devstoreaccount1;

Q_TO_PROCESS=video-to-processing
Q_PROCESSED=video-processed
CONTAINER_VIDEO=dacha-video
CONTAINER_DETECTED_IMG=dacha-detected-img

# Конфігурація моделі YOLO
YOLO_CONFIDENCE=0.45
YOLO_IOU_THRESHOLD=0.35

# Налаштування додатка
APP_LOG_LEVEL=INFO

```

В рядку підлючення слід звернути увагу на те що змінюється найменування host, а саме, замість localhost в composer варіанті прописується найменування сервісу compose, на **azurite**.

Запуск docker compose  виконується командою:


```bash
docker-compose -f  docker-compose.yml up  -d

```

- ключ  "-d"  означає detached. Я запкав без нього і зупиняв по CTRL+C

Підключення до логів контейнеру одного сервіса:

```bash
docker compose -f  docker-compose.yml  logs -f app
```

Якщо змінили програмний код worker  то треба видалити контейнер і образ, що був побудований docker composer:

```bash
docker container rm shimg-container  
docker image rm sh-py-ml-wkrker01-app 
```

## Розгортання додатку в azure

Перед розгортанням додатку в azure треба підключитися до сервісу azure container rgistry.

Розгортання додатку в azure  починається зі збору окремого образу додатку, його тегування та розміщщення в azure container registry.

- Побудувати новий образ (відміний від того, що для docker compose) 

```bash
docker build -t shimg-worker:latest -f Dockerfile .
```

- Поставити tag для завантаження образа в azure registry

```bash

docker tag shimg-worker acireg.azurecr.io/sh-ml-workers/shimg-worker
```

    - acireg.azurecr.io назва створеного container registry (acireg - для прикладу. Ви вкажете іншу назву репозиторію при створенні).
    - sh-ml-workers - назва registry (можна вказати іншу).
    - shimg-worker - назва образу, що був створений на попередньому кроці.

- Завантажити образ в azure registry

```bash
az acr login --name acireg
docker push acireg.azurecr.io/sh-ml-workers/shimg-worker
```

Далі створюємо **"Container App"** сервіс, який використає завантажений образ  acireg.azurecr.io/sh-ml-workers/shimg-worker.
Про створенні треба вказати env змінні, що  вказують на хмарні ресурси Blob Storage та Storage Queue.




## Тестування розгорнутого додатку

Для тестування, з існуючими налаштуваннями повинні бути створені черги:

- video-to-processingб,
- video-processed.

Створені контейнери на BlobStorage:

- dacha-video
- dacha-detect

Для тестування в контейнер **dacha-video** завантажено 2 тестових файли: **20250819-110439.avi**, **20250819-110439.avi**

Повідомлення, що публікується в чергу для обробки відеофайла **20250819-110439.avi** , тут немає нічого для детекції

```json
{

    "blobUrl": "http://127.0.0.1:10000/devstoreaccount1/dacha-video/20250819-110439.avi",
    "posted": "2025-06-01T22:03:02",
    "blobName": "dacha-video/20250819-110439.avi"
}

```

Повідомлення, що публікується в чергу для обробки відеофайла **20250819-110439.avi** , тут є об'єкт person для детекції

```json
{

    "blobUrl": "http://127.0.0.1:10000/devstoreaccount1/dacha-video/20250819-110439.avi",
    "posted": "2025-06-01T22:03:02",
    "blobName": "dacha-video/20250819-111832.avi"
}

```

В результаті оборобки  відеофайла **20250819-110439.avi** в контейнері **dacha-detect** побачимо віртуальний каталог з назво відеофайла, з деякою кількісю файлі [pic-02](#pic-02) та повідомлення в чергу **video-processed** [pic-03](#pic-03)

<kbd><img src="doc/pic-02.png" /></kbd>
<p style="text-align: center;"><a name="pic-02">pic-02</a></p>


<kbd><img src="doc/pic-03.png" /></kbd>
<p style="text-align: center;"><a name="pic-03">pic-03</a></p>


```json
{
    "blobUrl": "http://127.0.0.1:10000/devstoreaccount1/dacha-video/20250819-110439.avi", 
    "blobName": "dacha-video/20250819-111832.avi", 
    "status": "PROCESSED", 
    "start_timestamp": "2025-12-14T18:00:30.761319", 
    "stop_timestamp": "2025-12-14T18:00:37.427266", 
    "details": {}
}

```
