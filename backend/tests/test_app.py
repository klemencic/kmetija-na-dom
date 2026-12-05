from app import _url_baze


def test_url_baze_uporabi_gonilnik_psycopg2():
    assert _url_baze("postgres://u:g@h:5432/b") == "postgresql+psycopg2://u:g@h:5432/b"
    assert _url_baze("postgresql://u:g@h/b") == "postgresql+psycopg2://u:g@h/b"
    assert _url_baze("sqlite://") == "sqlite://"


def test_zdravje_in_vstopna_stran(client):
    assert client.get("/zdravje").get_json() == {"status": "ok"}
    assert client.get("/").status_code == 200
