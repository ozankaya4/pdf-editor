# Forma

[Forma’yı aç](https://pdf.ozankaya.net)

Türkçe PDF düzenleyicisi. Sayfadaki metin, görsel ve çizimler seçilebilir, taşınabilir ve boyutlandırılabilir. Düzenleyiciye metin, görsel, elle çizilmiş imza ve doldurulabilir form alanları eklenebilir. Taranmış sayfalarda metin tanıma için Türkçe ve İngilizce OCR bulunur.

Ana sayfada birleştirme, ayırma, sıkıştırma, döndürme, kırpma, filigran, sayfa numarası, şifreleme, parola ile kilit açma, onarma, PDF/A-2b, kamera ile tarama, form tanıma ve yan yana karşılaştırma bulunur. Word, PowerPoint, Excel, Markdown, HTML ve JPG dönüştürücüleri iki yönlüdür.

## Erişim ve saklama

Ziyaretçiler aynı ağ ve tarayıcı üzerinden saatte bir farklı belge yükleyebilir. Aynı belge üzerinde tekrar işlem yapılabilir. Yükleme sınırı istek başına ziyaretçilerde 12 MB, yetkili hesaplarda 64 MB’dır. Birleştirme ve karşılaştırma gibi iki farklı dosya gerektiren işlemler için yetkili hesap gerekir. Yönetici, `/admin` üzerinden üye oluşturabilir ve erişimi kaldırabilir. Oturumlar 24 saat geçerlidir.

SQLite yalnızca erişim bilgileri ve geçici kota kayıtları için kullanılır. Kota anahtarları IP ve dosyanın sunucu anahtarıyla alınmış özetlerini içerir. Belge içeriği, dosya adı ve açık IP adresi burada saklanmaz. Belgeler ve sonuçlar konteynerin geçici belleğinde işlenir. İşlem dizini yanıt oluşturulduğunda silinir. İndirme akışı kapanınca açık dosya da serbest bırakılır. Sunucudaki 15 dakikalık temizlik görevi bir saatten eski sahipsiz işlem dizinlerini ve süresi geçmiş kota, oturum ve giriş denemelerini temizler. Hesap kayıtları erişim kaldırılana kadar saklanır.

## Geliştirme ve test

Üretim imajı Python, PyMuPDF, LibreOffice, OCRmyPDF ve Tesseract içerir.

```sh
docker build -t forma .
docker run --rm --network none --read-only --tmpfs /tmp:rw,size=1g,mode=1777 forma python -m unittest discover -s tests -v
```

Dosya işleme servisini yerel olarak denemek için aşağıdaki komut kullanılabilir. Üretimde erişim kontrolünü ayrı ağ geçidi sağlar.

```sh
docker run --rm -p 127.0.0.1:8000:8000 forma gunicorn --timeout 330 --bind 0.0.0.0:8000 app:app
```

## Dağıtım

GitHub Actions, `main` dalına gelen push sonrasında üretim imajını oluşturup testleri çalıştırır. Başarılı sürüm, sunucudaki kısıtlı SSH komutuyla dağıtılır. Nginx, sağlık kontrolünü geçen ağ geçidine Unix soketi üzerinden geçer. Belge işleyici ayrı bir konteynerde çalışır. Hesap veritabanına ve dış ağa erişimi yoktur.

Sunucu kurulumu `ops/nginx.conf`, `ops/deploy` ve `ops/cleanup` dosyalarını kullanır. Yönetici hesabı sadece sunucu konsolundan `accounts.py owner` ile oluşturulur. Komut standart girdiden Werkzeug scrypt parola özeti alır.

## Lisans

Forma GNU Affero Genel Kamu Lisansı sürüm 3 kapsamında sunulur. Arayüzdeki “Kaynak kodu” bağlantısı yayındaki sürümün Git kaydını açar. Inter yazı tipinin lisansı `web/fonts/Inter-LICENSE.txt` içindedir.
