import os
import tempfile
import time 
import json
import sys

import logging
import img_worker.shjsonformatter
from datetime import datetime,timedelta
import uuid


import requests
import cv2
from ultralytics import YOLO 
import torch


from azure.storage.queue import QueueClient, TextBase64EncodePolicy
from azure.storage.blob import BlobServiceClient

container_video_name = "dacha-video"
container_detect_name = "dacha-detect"
RESPONSE_QUEUE_NAME = "video-process-response"

LOG_FORMAT = '%(asctime)s - %(levelname)s - %(name)s - %(message)s'
#logger = logging.getLogger('img_processor')
logger = logging.getLogger(__name__)

apploglevel=os.environ.get("LOGLEVEL")
if apploglevel==None:
    logger.setLevel(logging.DEBUG)
elif apploglevel=='DEBUG':
    logger.setLevel(logging.DEBUG)    
elif apploglevel=='INFO':
    logger.setLevel(logging.INFO)    
elif apploglevel=='WARNING':
    logger.setLevel(logging.WARNING)    
elif apploglevel=='ERROR':    
    logger.setLevel(logging.ERROR)    
elif apploglevel=='CRITICAL':
    logger.setLevel(logging.CRITICAL)    
else:
    logger.setLevel(logging.DEBUG)  

stream_handler = logging.StreamHandler(sys.stdout)
stream_handler.setFormatter(logging.Formatter(LOG_FORMAT))
if not logger.handlers:
    logger.addHandler(stream_handler)

logger.debug("debug message")
MODEL_PATH = "yolov8n.pt"
if os.path.exists(MODEL_PATH):
    yolo_model = YOLO(MODEL_PATH)
    logger.debug("Модель успішно завантажено з локального файлу.")
else:
    logger.debug(f"Помилка: Файл моделі не знайдено за шляхом {MODEL_PATH}")
logger.debug(f"YOLO model ready: {yolo_model.info()}")

def process_task(task_message, task_id):
    """
    Обробляє завдання з черги
    """

    start_timestamp=datetime.now().isoformat()
    logger.debug(f"Strarting process_task {start_timestamp}")
    logger.debug(f"processing task id: {task_id} with message: {task_message}")

   
    connection_string = os.environ.get("Q_SRVC_CONNECT")
    if not connection_string:
        raise ValueError("Q_SRVC_CONNECT environment variable is not set.")
    
    blob_service_client = BlobServiceClient.from_connection_string(connection_string)
    container_client = blob_service_client.get_container_client(container_detect_name)

    temp_dir = tempfile.gettempdir()
    fblob = task_message["blobName"].replace(f'{container_video_name}/', '')
    local_path=download_blob_from_storage( task_message["blobName"] )
    logger.debug(f"Opening video file: {local_path} using OpenCV")
    cap = cv2.VideoCapture(local_path)
    if not cap.isOpened():
        logger.error(f"Open CV can not open the file: {local_path}")
        raise ValueError(f"Open CV can not open the file: {local_path}")
    # Аналіз кожного кадру
    logger.debug(f"Start processing video frames from {local_path}")
    frame_number = 0
    detections_count = 0
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
        frame_number += 1
        # Пропускаємо деякі кадри для підвищення швидкості
        if frame_number % 5 != 0:
            continue

        # Детекція об'єктів
        results = yolo_model(frame)
        # Обробка результатів
        for r in results:
            for box in r.boxes:
                class_name = yolo_model.names[int(box.cls)]
                confidence = box.conf.item()
                
                if confidence > 0.5: # Поріг впевненості
                    logger.info(f"На кадрі {frame_number} виявлено об'єкт: {class_name} з впевненістю: {confidence:.2f}")
                    
                    # Приклад: якщо виявлено людину, можемо зберегти скріншот
                    detections_count += 1
                    if class_name == 'person':
                        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                        local_screenshot_name = f"{fblob}_detect_person_{frame_number}_{timestamp}.jpg"
                        # Формування імені блобу з префіксом каталогу
                        screenshot_name = f"{fblob}/detect_person_{frame_number}_{timestamp}.jpg"

                        # 1. Визначення метаданих у вигляді словника
                        video_name_prefix = os.path.splitext(fblob)[0]
                        custom_metadata = {
                            "video_source": fblob,      
                            "detection_class": class_name,
                            "detection_confidence": f"{confidence:.2f}",
                            "frame_number": str(frame_number),     
                            "processing_time_utc": datetime.utcnow().isoformat()
                        }

                        logger.debug(f"metadata for blob " + json.dumps( custom_metadata ))

                        cv2.imwrite(f"{temp_dir}/{local_screenshot_name}", frame)
                        
                        #Завантаження скріншоту в Blob Storage
                        screenshot_blob_client = container_client.get_blob_client(screenshot_name)
                        logger.debug(f"Uploading screenshot to blob: {temp_dir}/{local_screenshot_name} to {screenshot_name} ")
                        with open(f"{temp_dir}/{local_screenshot_name}", "rb") as data:
                            screenshot_blob_client.upload_blob(data, metadata=custom_metadata, overwrite=True)
                            logging.info(f"Скріншот завантажено: {local_screenshot_name} в {screenshot_name}")
                        logger.debug(f"Remove processed screenshot: {temp_dir}/{local_screenshot_name}")
                        os.remove(f"{temp_dir}/{local_screenshot_name}")
                        pass
                    elif class_name == 'car':
                        # Логіка для автомобіля
                        logger.debug(f"CAR DETECTED")
                        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                        local_screenshot_name = f"{fblob}_detect_car_{frame_number}_{timestamp}.jpg"
                        # Формування імені блобу з префіксом каталогу
                        screenshot_name = f"{fblob}/detect_car_{frame_number}_{timestamp}.jpg"

                        # 1. Визначення метаданих у вигляді словника
                        video_name_prefix = os.path.splitext(fblob)[0]
                        custom_metadata = {
                            "video_source": fblob,      
                            "detection_class": class_name,
                            "detection_confidence": f"{confidence:.2f}",
                            "frame_number": str(frame_number),     
                            "processing_time_utc": datetime.utcnow().isoformat()
                        }

                        logger.debug(f"metadata for blob " + json.dumps( custom_metadata ))

                        cv2.imwrite(f"{temp_dir}/{local_screenshot_name}", frame)
                        
                        #Завантаження скріншоту в Blob Storage
                        screenshot_blob_client = container_client.get_blob_client(screenshot_name)
                        logger.debug(f"Uploading screenshot to blob: {temp_dir}/{local_screenshot_name} to {screenshot_name} ")
                        with open(f"{temp_dir}/{local_screenshot_name}", "rb") as data:
                            screenshot_blob_client.upload_blob(data, metadata=custom_metadata, overwrite=True)
                            logging.info(f"Скріншот завантажено: {local_screenshot_name} в {screenshot_name}")
                        logger.debug(f"Remove processed screenshot: {temp_dir}/{local_screenshot_name}")
                        os.remove(f"{temp_dir}/{local_screenshot_name}")
                        pass
                    elif class_name in ['dog', 'cat']:
                        # Логіка для тварин
                        logger.debug(f"DOG OR CAT DETECTED")
                        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                        local_screenshot_name = f"{fblob}_detect_dogcat_{frame_number}_{timestamp}.jpg"
                        # Формування імені блобу з префіксом каталогу
                        screenshot_name = f"{fblob}/detect_dogcat_{frame_number}_{timestamp}.jpg"

                        # 1. Визначення метаданих у вигляді словника
                        video_name_prefix = os.path.splitext(fblob)[0]
                        custom_metadata = {
                            "video_source": fblob,      
                            "detection_class": class_name,
                            "detection_confidence": f"{confidence:.2f}",
                            "frame_number": str(frame_number),     
                            "processing_time_utc": datetime.utcnow().isoformat()
                        }

                        logger.debug(f"metadata for blob " + json.dumps( custom_metadata ))

                        cv2.imwrite(f"{temp_dir}/{local_screenshot_name}", frame)
                        
                        #Завантаження скріншоту в Blob Storage
                        screenshot_blob_client = container_client.get_blob_client(screenshot_name)
                        logger.debug(f"Uploading screenshot to blob: {temp_dir}/{local_screenshot_name} to {screenshot_name} ")
                        with open(f"{temp_dir}/{local_screenshot_name}", "rb") as data:
                            screenshot_blob_client.upload_blob(data, metadata=custom_metadata, overwrite=True)
                            logging.info(f"Скріншот завантажено: {local_screenshot_name} в {screenshot_name}")
                        logger.debug(f"Remove processed screenshot: {temp_dir}/{local_screenshot_name}")
                        os.remove(f"{temp_dir}/{local_screenshot_name}")
                        pass



    logger.debug(f"processed message {frame_number}")
    cap.release()
    logger.debug(f"Remove processed vieo: {local_path}")
    os.remove(local_path)
    stop_timestamp=datetime.now().isoformat()
    logger.debug(f"Публікую в чергу відповідь про результат обробки")

    response_data = {
        "instance_id": task_message["instance_id"],
        "blobURL": task_message["blobUrl"],
        "blobName": task_message["blobName"],
        "status": "PROCESSED",
        "start_timestamp": start_timestamp,
        "stop_timestamp": stop_timestamp,
        "details": {}    
    }



    logger.debug("!!!SendToQueue: " + json.dumps(response_data, ensure_ascii=False ))
    send_processing_response( response_data )

def download_blob_from_storage(blob_name: str):
    """
    Завантажує файл з Azure Blob Storage в тимчасовий локальний файл.
    """
    logger.debug("download_blob_from_storage")
    logger.info(f"Attempting to download blob: {blob_name}")
    temp_dir = tempfile.gettempdir()
    connection_string = os.environ.get("Q_SRVC_CONNECT")

    if not connection_string:
        raise ValueError("AzureWebJobsStorage environment variable is not set.")
    
    # Створення клієнта для Blob Storage
    logger.info(f"1. Підключня до Blob Storage з контейнером: {container_video_name}")
    blob_service_client = BlobServiceClient.from_connection_string(connection_string)
    container_client = blob_service_client.get_container_client(container_video_name)
    new_blob_name = blob_name.replace( f'{container_video_name}/', '')
    blob_client = container_client.get_blob_client(new_blob_name)
    local_path = os.path.join(temp_dir, new_blob_name)
    logger.info(f"8. Downloading to local path: {local_path}")
    
    try:
        # Завантаження вмісту блоба в локальний файл
        logger.info(f"9. Відкриваю файл для обробкиЖ {local_path}")
        with open(local_path, "wb") as download_file:
            download_file.write(blob_client.download_blob().readall())
        
        logger.info(f"Successfully downloaded blob to {local_path}")
        return local_path
    except Exception as e:
        logger.error(f"Failed to download blob {blob_name}: {e}")
        return None

def send_processing_response(  response_data):
    """
     Відправляє повідомлення до черги - відповіді після обробки відео
    """
    q_srvc_connect = os.getenv("Q_SRVC_CONNECT","")
    q_processed = os.getenv("Q_PROCESSED", "")
    logger.debug("Трансформую повідомлення в char...")
    json_message = json.dumps(response_data)
    logger.debug( f"Відправляю повідомлення в чергу-відповідь про успішну обробку відео {json_message}" )
    try:
        response_queue_client = QueueClient.from_connection_string(
            conn_str=q_srvc_connect, 
            queue_name=q_processed,
            message_encode_policy=TextBase64EncodePolicy()
        )
        logger.debug("Публікую повідомленя")
        response_queue_client.send_message(
            json_message
        )
        
        logger.debug(f"✅ Повідомлення про завершення обробки відправлено до черги { q_processed}.")
        logger.debug(f"   Статус: { response_data['status'] }")
        logger.debug(f"   blobURL: { response_data['blobURL'] }")
        logger.debug(f"ver=3")

    except Exception as e:
        logger.error(f"❌ Помилка при відправці повідомлення до черги: {e}")
    finally:
        response_queue_client.close()
        logger.debug("З'єднання  закрито")    


def main():
    """
    Головна функція обробника
    """
    logger.debug("Читаю налаштування")

    q_srvc_connect = os.getenv("Q_SRVC_CONNECT","")
    q_to_process = os.getenv("Q_TO_PROCESS", "")
    q_processed = os.getenv("Q_PROCESSED", "")

    logger.debug("Підключаюся до ......")
    logger.debug(f"Підключення до сервера: {q_srvc_connect}")
    logger.debug(f"Читаю з черги: {q_to_process}")
    queue_client = None
    try:
        logger.debug(f"Підключаюся до: {q_srvc_connect}")
        logger.debug(f"Чиаю з черги: {q_to_process}")
        
        queue_client = QueueClient.from_connection_string(q_srvc_connect,  queue_name=q_to_process) # Ініціалізація клієнта черги

        # Головний цикл опитування черги
        logger.debug( f"Починаю питуання черги {q_to_process}")
        while True:
            messages = queue_client.receive_messages(messages_per_page=1, visibility_timeout=300) # Опитування
            for msg in messages:
                if msg.content is None:
                    continue
                else: 
                    logger.debug(f"Отримано повідомлення: {msg.id} inserted on {msg.inserted_on}")
                    task = json.loads(msg.content)
                    process_task(task, msg.id)
                    queue_client.delete_message(msg) # Видалення повідомлення після успішної роботи
            time.sleep(5) # Пауза перед наступним опитуванням

    except Exception as e:
        logger.debug(f"Failed to establish connection : {e}")
        sys.exit(1)

    finally:
        queue_client.close()
        logger.debug("З'єднання  закрито")

