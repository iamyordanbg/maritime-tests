"""
Cloudflare R2 клиент за снимките към тестови въпроси.

R2 е S3-compatible обектно хранилище — ползваме boto3 със custom endpoint.
Всички настройки идват от Railway environment variables:

    R2_ACCOUNT_ID          - Cloudflare Account ID
    R2_ACCESS_KEY_ID       - от R2 API токена
    R2_SECRET_ACCESS_KEY   - от R2 API токена
    R2_BUCKET_NAME         - напр. "marad-test"
    R2_PUBLIC_URL          - публичният r2.dev адрес (или custom domain по-късно),
                             напр. "https://pub-xxxxxxxx.r2.dev"

Ако тези променливи липсват (напр. локална разработка без R2 достъп),
is_r2_configured() връща False и images.py пада обратно на Postgres
хранилището — без да чупи нищо, докато R2 setup-ът не е завършен.
"""
import os

_client = None


def is_r2_configured():
    return all([
        os.environ.get('R2_ACCOUNT_ID'),
        os.environ.get('R2_ACCESS_KEY_ID'),
        os.environ.get('R2_SECRET_ACCESS_KEY'),
        os.environ.get('R2_BUCKET_NAME'),
        os.environ.get('R2_PUBLIC_URL'),
    ])


def _get_client():
    global _client
    if _client is None:
        import boto3
        from botocore.config import Config
        account_id = os.environ['R2_ACCOUNT_ID']
        _client = boto3.client(
            's3',
            endpoint_url=f'https://{account_id}.r2.cloudflarestorage.com',
            aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'],
            aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'],
            region_name='auto',
            config=Config(max_pool_connections=32),   # >= паралелните качвания (иначе връзките се изхвърлят)
        )
    return _client


def _bucket():
    return os.environ['R2_BUCKET_NAME']


def _key_for(test_id, question_id, fmt):
    return f"tests/{test_id}/questions/{question_id}.{fmt}"


def upload_bytes(key, body, content_type):
    """Качва обект в R2 под дадения ключ. Връща публичния URL."""
    _get_client().put_object(
        Bucket=_bucket(),
        Key=key,
        Body=body,
        ContentType=content_type,
        CacheControl='public, max-age=2592000',  # 30 дни
    )
    return public_url_for(key)


def delete_key(key):
    _get_client().delete_object(Bucket=_bucket(), Key=key)


def upload_image(test_id, question_id, img_bytes, fmt):
    """Качва снимка на тестов въпрос в R2. Връща публичния URL."""
    mimetype = 'image/png' if fmt == 'png' else 'image/jpeg'
    return upload_bytes(_key_for(test_id, question_id, fmt), img_bytes, mimetype)


def copy_image(src_test_id, dst_test_id, question_id, fmt):
    """Копира снимка в R2 от един тест към друг (без теглене). Връща новия ключ."""
    src, dst = _key_for(src_test_id, question_id, fmt), _key_for(dst_test_id, question_id, fmt)
    _get_client().copy_object(Bucket=_bucket(), Key=dst,
                              CopySource={'Bucket': _bucket(), 'Key': src})
    return dst


def delete_image(test_id, question_id, fmt):
    delete_key(_key_for(test_id, question_id, fmt))


def delete_all_for_test(test_id, question_ids_formats):
    """question_ids_formats: списък от (question_id, format) двойки."""
    client = _get_client()
    objects = [{'Key': _key_for(test_id, qid, fmt)} for qid, fmt in question_ids_formats]
    if not objects:
        return
    # delete_objects приема максимум 1000 наведнъж
    for i in range(0, len(objects), 1000):
        client.delete_objects(Bucket=_bucket(), Delete={'Objects': objects[i:i+1000]})


def public_url_for(key):
    base = os.environ['R2_PUBLIC_URL'].rstrip('/')
    return f"{base}/{key}"


def public_url_for_image(test_id, question_id, fmt):
    return public_url_for(_key_for(test_id, question_id, fmt))


def move_image(test_id, from_id, to_id, fmt):
    """Премества снимка в R2 под друг номер в същия тест: копира към новия ключ и чак тогава трие стария. Връща новия ключ."""
    src, dst = _key_for(test_id, from_id, fmt), _key_for(test_id, to_id, fmt)
    _get_client().copy_object(Bucket=_bucket(), Key=dst, CopySource={'Bucket': _bucket(), 'Key': src})
    delete_key(src)
    return dst
