import boto3
import os
import pandas as pd
from botocore.exceptions import ClientError

REGION = "eu-central-1"
KEY_NAME = "ec2-keypair-lab5"
BUCKET_NAME = "olkh-lab5-bucket"          
INSTANCE_TYPE = "t3.micro"               

AMI_PARAMETER = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-6.1-x86_64"


def get_latest_ami():
    ssm = boto3.client('ssm', region_name=REGION)
    response = ssm.get_parameter(Name=AMI_PARAMETER)
    return response['Parameter']['Value']

def create_key_pair():
    ec2 = boto3.client('ec2', region_name=REGION)
    try:
        key_pair = ec2.create_key_pair(KeyName=KEY_NAME)
        private_key = key_pair['KeyMaterial']
        key_file = f"C:\\temp\\{KEY_NAME}.pem"
        os.makedirs("C:\\temp", exist_ok=True)
        with open(key_file, "w") as f:
            f.write(private_key)
        os.chmod(key_file, 0o400)
        print(f" Ключову пару створено: {key_file}")
        return key_file
    except ClientError as e:
        if "InvalidKeyPair.Duplicate" in str(e):
            print(f" Ключ {KEY_NAME} вже існує")
            return f"C:\\temp\\{KEY_NAME}.pem"
        else:
            print(f" Помилка створення ключа: {e}")
            raise

def create_ec2_instance():
    ec2 = boto3.client('ec2', region_name=REGION)
    ami_id = get_latest_ami()
    try:
        response = ec2.run_instances(
            ImageId=ami_id,
            MinCount=1,
            MaxCount=1,
            InstanceType=INSTANCE_TYPE,
            KeyName=KEY_NAME,
            TagSpecifications=[{
                'ResourceType': 'instance',
                'Tags': [{'Key': 'Name', 'Value': 'lab5-demo'}]
            }]
        )
        instance_id = response['Instances'][0]['InstanceId']
        print(f" EC2 інстанс успішно створено! ID: {instance_id}")
        return instance_id
    except ClientError as e:
        print(f" Помилка при створенні інстансу EC2: {e}")
        raise

def create_s3_bucket():
    s3 = boto3.client('s3', region_name=REGION)
    try:
        s3.create_bucket(
            Bucket=BUCKET_NAME,
            CreateBucketConfiguration={'LocationConstraint': REGION}
        )
        print(f" S3 бакет створено: {BUCKET_NAME}")
    except ClientError as e:
        if "BucketAlreadyExists" in str(e) or "BucketAlreadyOwnedByYou" in str(e):
            print(f" Бакет {BUCKET_NAME} вже існує")
        else:
            print(f" Помилка створення бакету: {e}")
            raise

def upload_test_file_to_s3():
    s3 = boto3.client('s3')
    file_name = "test-data.csv"
    with open(file_name, "w", encoding="utf-8") as f:
        f.write("Year,Value,Description\n2025,100500,Test data\n2026,999999,Lab5 data")
    
    try:
        s3.upload_file(file_name, BUCKET_NAME, "data.csv")
        print(" Тестовий файл data.csv завантажено в S3")
    except ClientError as e:
        print(f" Помилка завантаження файлу: {e}")
        raise

def read_from_s3():
    s3 = boto3.client('s3')
    try:
        obj = s3.get_object(Bucket=BUCKET_NAME, Key="data.csv")
        df = pd.read_csv(obj['Body'])
        print("\n Дані з S3 (перші рядки):")
        print(df.head())
    except ClientError as e:
        if "NoSuchKey" in str(e):
            print(" Файл data.csv не знайдено в бакеті")
        else:
            print(f" Помилка читання з S3: {e}")


def terminate_all_lab_instances():
    ec2 = boto3.client('ec2', region_name=REGION)
    
    try:
        response = ec2.describe_instances(
            Filters=[
                {'Name': 'tag:Name', 'Values': ['lab5-demo']},
                {'Name': 'instance-state-name', 'Values': ['pending', 'running', 'stopping', 'stopped']}
            ]
        )
        
        instances_to_terminate = []
        
        for reservation in response.get('Reservations', []):
            for instance in reservation.get('Instances', []):
                instance_id = instance['InstanceId']
                state = instance['State']['Name']
                instances_to_terminate.append(instance_id)
                print(f"   Знайдено інстанс: {instance_id} (стан: {state})")
        
        if not instances_to_terminate:
            print("Не знайдено жодного інстансу подібного ")
            return
        
        print(f"\n Термінуємо {len(instances_to_terminate)} інстанс...")
        ec2.terminate_instances(InstanceIds=instances_to_terminate)
        
        print(f" Успішно відправлено на термінанцію: {instances_to_terminate}")
        
    except Exception as e:
        print(f" Помилка при пошуку/термінанції інстансів: {e}")


def delete_s3_bucket():
    s3 = boto3.resource('s3')
    bucket = s3.Bucket(BUCKET_NAME)
    try:
        print(f"\n Очищаємо та видаляємо бакет {BUCKET_NAME}...")
        bucket.objects.all().delete()
        bucket.delete()
        print(f" Бакет {BUCKET_NAME} успішно видалено")
    except Exception as e:
        if "NoSuchBucket" in str(e):
            print(f" Бакет {BUCKET_NAME} вже не існує")
        else:
            print(f" Помилка видалення бакету: {e}")

if __name__ == "__main__":
    
    choice = input("\n1 - Створити інфраструктуру\n2 - Видалити інстанси + бакет\nВаш вибір (1/2): ")
    
    if choice == "1":
        create_key_pair()
        instance_id = create_ec2_instance()
        create_s3_bucket()
        upload_test_file_to_s3()
        read_from_s3()
        
        print(f"\n Створено ")
        print(f"   EC2 ID     : {instance_id}")
        print(f"   S3 Bucket  : {BUCKET_NAME}")
        
    elif choice == "2":
        terminate_all_lab_instances()
        delete_s3_bucket()
        print("\n Очищення завершено.")
    
    else:
        print("Невірний вибір.")
