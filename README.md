# Yedek Kıyasla · 0.1

İki klasördeki dosyaları göreli yol ve SHA-256 içerik özetiyle karşılaştırır.
Aynı boyutta olsa da içeriği farklı dosyaları bulur. Dosya tarihine göre
karar vermez. Kopyalama, silme, eşitleme veya ağ bağlantısı yapmaz.

## Kullanım

Windows'ta Python 3.10 veya daha yeni bir sürüm kurulu olmalı. Grafik arayüz
için Python kurulumundaki Tcl/Tk seçeneği açık olmalı. ZIP’i tamamen çıkardıktan
sonra `Baslat.cmd` dosyasına çift tıklayın. İlk klasörü, ardından ikinci
klasörü seçip **Karşılaştır**’a basın.

PowerShell veya Komut İstemi üzerinden terminalde çalıştırmak için:

```powershell
py -3 .\yedek_kiyasla.py "D:\Orijinal" "E:\Yedek"
```

| Çıkış kodu | Sonuç |
|---|---|
| 0 | Taranan bütün dosyalar eşleşti. |
| 1 | Bir tarafta eksik dosya veya içerik farkı var. |
| 2 | Tarama eksik; sonuç, tam eşleşme sayılmaz. |

Yalnızca normal dosyalar karşılaştırılır. Boş klasörler, izinler ve dosya
tarihleri karşılaştırılmaz. Göreli adlar yazıldığı gibi kıyaslanır; büyük-küçük
harf farkı da yol farkıdır. Sembolik bağlantılar, Windows junction’ları ve diğer
yeniden yönlendirmeler atlanır ve raporlanır. Okunamayan bir klasörde karşı
tarafta görülen dosyalar “eksik” sayılmaz; durum doğrulanamamış olarak kalır.

Karşılaştırmadan önce yedekleme ve yazma işlemlerinin bitmesini bekleyin.
Araç bütün dosyaları okuduğundan büyük yedeklerde süre diske ve boyuta bağlıdır.
Tarama diskin anlık görüntüsünü almaz; dosya içeriği taramadan sonra değişebilir.

## Testler

```powershell
py -3 -m unittest -v
```

Testler geçici klasörlerde sahte dosyalar kullanır. Lisans: MIT.
