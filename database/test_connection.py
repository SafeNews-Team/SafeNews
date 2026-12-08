from uuid import uuid4
from database import get_db


def main():
    db = get_db()
    articles = db.table('articles').select('id,title,content_type').limit(5).execute().data
    print(f'Connected! Read {len(articles)} article(s).')
    for article in articles:
        print(article['id'], article['content_type'], article['title'])
    test_id = str(uuid4())
    try:
        db.table('users').insert({'id': test_id, 'display_name': 'connection-test'}).execute()
        rows = db.table('users').select('id,display_name').eq('id', test_id).execute().data
        assert len(rows) == 1 and rows[0]['display_name'] == 'connection-test'
        print('Write and read-back OK')
    finally:
        db.table('users').delete().eq('id', test_id).execute()
    assert not db.table('users').select('id').eq('id', test_id).execute().data
    print('Cleanup OK')


if __name__ == '__main__':
    main()
