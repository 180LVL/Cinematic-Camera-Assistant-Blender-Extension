"""Turkish interface (Blender's own translation system).

When Blender's interface language is Turkish (Preferences > Interface > Translation), every panel,
button, option and message of the add-on is shown in Turkish; otherwise it stays English.
Each line below is ``English<TAB>Türkçe``. Texts with {placeholders} keep the same placeholders.
"""

import bpy

TR = r"""
Home	Ana Sayfa
Smart Camera	Akıllı Kamera
Library	Kütüphane
Animation	Animasyon
Lens & Focus	Lens ve Odak
Cinematic FX	Sinematik Efekt
Studio	Stüdyo
Composition	Kompozisyon
Shots	Çekimler
Production	Prodüksiyon
Export	Dışa Aktar
Cinematic Camera Pro	Cinematic Camera Pro
360° Product Spin	360° Ürün Dönüşü
Advanced Camera Positioning	Gelişmiş Kamera Konumlandırma
Anamorphic Look	Anamorfik Görünüm
Animatic & Edit Export	Animatik ve Kurgu Aktarımı
Batch Product Shoot	Toplu Ürün Çekimi
Camera From View & Live Recording	Görünümden Kamera ve Canlı Kayıt
Camera Movement	Kamera Hareketi
Camera Path & A → B	Kamera Yolu ve A → B
Camera Preview & Comparison	Kamera Önizleme ve Karşılaştırma
Cinematic Camera Shake	Sinematik Kamera Sarsıntısı
Cinematic Lighting Studio	Sinematik Işık Stüdyosu
Composition Assistant	Kompozisyon Asistanı
Compositor Post-Production	Compositor Post-Prodüksiyon
Film & Animation Production	Film ve Animasyon Prodüksiyonu
Lens & Camera System	Lens ve Kamera Sistemi
Live Director & Music Cuts	Canlı Yönetmen ve Müzik Kesmeleri
Motion Blur	Hareket Bulanıklığı
Multi-Camera Coverage	Çoklu Kamera Kapsamı
Output Formats	Çıktı Formatları
Podium & Cards	Podyum ve Kartlar
Preset Library	Ön Ayar Kütüphanesi
Product Commercial Production	Ürün Reklamı Prodüksiyonu
Production Export	Prodüksiyon Dışa Aktarımı
Render Queue & Storyboard	Render Kuyruğu ve Storyboard
Rig Controls	Rig Kontrolleri
Shot Manager	Çekim Yöneticisi
Smart Cinematic Camera	Akıllı Sinematik Kamera
Smart Depth of Field & Focus	Akıllı Alan Derinliği ve Odak
Social Media Formats	Sosyal Medya Formatları
Studio & About	Stüdyo ve Hakkında
Studio Backdrop	Stüdyo Fonu
Subject & Analysis	Konu ve Analiz
Transparent PNG (E-commerce)	Şeffaf PNG (E-ticaret)
Viewport Guides	Viewport Kılavuzları
Wall Avoidance	Duvardan Kaçınma
A/B Toggle	A/B Geçişi
Add Backdrop	Fon Ekle
Add Cards	Kart Ekle
Add Podium	Podyum Ekle
Analyze Subject	Konuyu Analiz Et
Animate A → B	A → B Canlandır
Apply Camera Format	Kamera Formatını Uygula
Apply Camera Shake	Kamera Sarsıntısı Uygula
Apply Composition	Kompozisyonu Uygula
Apply Focus Settings	Odak Ayarlarını Uygula
Apply Guides	Kılavuzları Uygula
Apply Lens Preset	Lens Ön Ayarını Uygula
Apply Lens	Lensi Uygula
Apply Motion Blur	Hareket Bulanıklığını Uygula
Apply Movement	Hareketi Uygula
Apply Output Format	Çıktı Formatını Uygula
Avoid Walls	Duvarlardan Kaçın
Build Lighting	Işığı Kur
Build Product Commercial	Ürün Reklamını Kur
Camera From View	Görünümden Kamera
Cinematic Camera Assistant Pro	Cinematic Camera Assistant Pro
Clear Cuts	Kesmeleri Temizle
Clear Preview Range	Önizleme Aralığını Kaldır
Clear Rig Animation	Rig Animasyonunu Temizle
Clear Wall Avoidance	Duvardan Kaçınmayı Kaldır
Convert to Cinematic Rig	Sinematik Rig'e Dönüştür
Create 360° Spin	360° Dönüş Oluştur
Create Action Shot	Aksiyon Çekimi Oluştur
Create Rack Focus	Odak Kaydırma Oluştur
Create Shot	Çekim Oluştur
Create Storyboard	Storyboard Oluştur
Create Timeline Markers	Zaman Çizelgesi İşaretçileri Oluştur
Cut Here	Burada Kes
Cut to the Beat	Ritme Göre Kes
Cuts to Shots	Kesmeleri Çekime Dönüştür
Cycle Cameras	Kameralar Arasında Geç
Delete Cinematic Camera	Sinematik Kamerayı Sil
Delete Preset	Ön Ayarı Sil
Delete Shot	Çekimi Sil
Dialogue Coverage	Diyalog Kapsamı
Disable DoF	Alan Derinliğini Kapat
Duplicate Preset	Ön Ayarı Çoğalt
Duplicate Shot	Çekimi Çoğalt
Enable Cinematic FX	Sinematik Efekti Aç
Export Edit (EDL / XML)	Kurguyu Aktar (EDL / XML)
Export FBX	FBX Olarak Aktar
Export Preset	Ön Ayarı Dışa Aktar
Export Production Presets	Prodüksiyon Ön Ayarlarını Aktar
Export Shot Metadata	Çekim Bilgilerini Aktar
Follow Camera	Takip Kamerası
Follow Curve	Eğriyi Takip Et
Generate Camera Coverage	Kamera Kapsamı Oluştur
Generate Shot Sequence	Çekim Sırası Oluştur
Generate Smart Camera	Akıllı Kamera Oluştur
Go to Pose	Poza Git
Import Preset	Ön Ayar İçe Aktar
Isolate Studio Lights	Stüdyo Işıklarını Ayır
Live Director	Canlı Yönetmen
Load Preset	Ön Ayarı Yükle
Move Shot	Çekimi Taşı
New Path Curve	Yeni Yol Eğrisi
No	Hayır
Yes	Evet
One-Click Cinematic Setup	Tek Tıkla Sinematik Kurulum
Open Cinematic Studio Workspace	Sinematik Stüdyo Çalışma Alanını Aç
Open Demo Scene	Demo Sahneyi Aç
Open Folder	Klasörü Aç
Preview Camera Path	Kamera Yolunu Önizle
Preview Shot	Çekimi Önizle
Record Camera Live	Kamerayı Canlı Kaydet
Redo	Yinele
Undo	Geri Al
Reframe Active Camera	Aktif Kamerayı Yeniden Kadrajla
Refresh Presets	Ön Ayarları Yenile
Remove Anamorphic Look	Anamorfik Görünümü Kaldır
Remove Backdrop	Fonu Kaldır
Remove CCA Lights	CCA Işıklarını Kaldır
Remove Cards	Kartları Kaldır
Remove Plugin Nodes	Eklenti Düğümlerini Kaldır
Remove Podium	Podyumu Kaldır
Remove Shadow Floor	Gölge Zeminini Kaldır
Remove Shake	Sarsıntıyı Kaldır
Remove Spin	Dönüşü Kaldır
Rename Preset	Ön Ayarı Yeniden Adlandır
Rename Shot	Çekimi Yeniden Adlandır
Render 360° Images	360° Görselleri Render Al
Render All Formats	Tüm Formatları Render Al
Render Animatic	Animatik Render Al
Render Shots	Çekimleri Render Al
Render Transparent PNG	Şeffaf PNG Render Al
Reset Everything	Her Şeyi Sıfırla
Reset Everything?	Her şey sıfırlansın mı?
Reset Panel Settings	Panel Ayarlarını Sıfırla
Reset Panel Settings?	Panel ayarları sıfırlansın mı?
Reset Plugin Effects	Eklenti Efektlerini Sıfırla
Reset Settings	Ayarları Sıfırla
Save Blender Project	Blender Projesini Kaydet
Save Custom Preset	Özel Ön Ayarı Kaydet
Save Shot Preset	Çekim Ön Ayarını Kaydet
Select Rig Control	Rig Kontrolünü Seç
Set Pose	Pozu Kaydet
Shoot All Products	Tüm Ürünleri Çek
Side-by-Side Compare	Yan Yana Karşılaştır
Stop Queue	Kuyruğu Durdur
Switch Active Camera	Aktif Kamerayı Değiştir
View Camera	Kameraya Bak
Whip-Pan Transition	Hızlı Pan Geçişi
4-Camera Coverage	4 Kameralı Kapsam
A/B	A/B
Action Scene	Aksiyon Sahnesi
Activate	Etkinleştir
Active object = character A	Aktif nesne = A karakteri
Add Shake	Sarsıntı Ekle
Add to Shots	Çekimlere Ekle
Aim Constraints	Hedef Kısıtlamaları
All Formats	Tüm Formatlar
Analyze	Analiz Et
Animatic (MP4)	Animatik (MP4)
Apply Settings	Ayarları Uygula
Aspect	En-Boy Oranı
Bounce Cards & Flags	Yansıtıcı Kartlar ve Bayraklar
Camera Data (live)	Kamera Verisi (canlı)
Camera Only	Yalnızca Kamera
Camera guides (native)	Kamera kılavuzları (yerleşik)
Character B:	B Karakteri:
Character Framing	Karakter Kadrajı
Clear	Temizle
Compositor Look	Compositor Görünümü
Create	Oluştur
Create Follow Camera	Takip Kamerası Oluştur
Create Spin	Dönüş Oluştur
Curve	Kavis
Cut	Kes
Cut to the Music	Müziğe Göre Kes
Depth of Field	Alan Derinliği
Dist.	Mes.
Editing Software	Kurgu Programları
Establishing	Açılış
Existing Animation:	Mevcut Animasyon:
Export Camera Animation (FBX)	Kamera Animasyonunu Aktar (FBX)
Export Camera Rig (FBX)	Kamera Rig'ini Aktar (FBX)
Export Cameras (FBX)	Kameraları Aktar (FBX)
Export Folder:	Dışa Aktarma Klasörü:
Extend Range	Aralığı Uzat
Film	Film
Focus Object:	Odak Nesnesi:
Follow / Tracking Camera	Takip Kamerası
Follow Animation	Animasyonu Takip Et
Follow a Curve	Eğriyi Takip Et
Frames	Kare
Generate Camera	Kamera Oluştur
Generate a camera to animate it.	Canlandırmak için bir kamera oluşturun.
Guide	Kılavuz
Hero	Kahraman
Hide Others	Diğerlerini Gizle
History	Geçmiş
Import	İçe Aktar
Keep in Focus	Odakta Tut
Live Recording	Canlı Kayıt
Load Preset Library	Ön Ayar Kütüphanesini Yükle
Look (live)	Görünüm (canlı)
Look Through	Kameradan Bak
Make Rig	Rig Yap
Move	Hareket
Next	Sonraki
No activation required	Etkinleştirme gerekmez
No active camera	Aktif kamera yok
No active camera.	Aktif kamera yok.
No add-on changes yet	Henüz eklenti değişikliği yok
Notes	Notlar
OTS	Omuz Üstü
One-Click	Tek Tık
One-Click Setup	Tek Tıkla Kurulum
Output Format	Çıktı Formatı
POV	Bakış Açısı
Podium	Podyum
Pose A → B	A → B Pozu
Preview	Önizleme
Preview & Play	Önizle ve Oynat
Previous	Önceki
Product	Ürün
Quick Tools	Hızlı Araçlar
Quick menu: F7 in the 3D Viewport	Hızlı menü: 3D Görünümde F7
Rack Focus	Odak Kaydırma
Reframe	Yeniden Kadrajla
Render Images	Görselleri Render Al
Replace Previous	Öncekinin Yerine
Restore	Geri Yükle
Save	Kaydet
Save Copy	Kopyasını Kaydet
Segments	Bölüm
Self Light	Kendi Işığı
Sequence Shots	Çekimleri Sırala
Set Frame Rate	Kare Hızını Ayarla
Shape (on Rebuild)	Şekil (yeniden oluşturunca)
Shot	Çekim
Show Path	Yolu Göster
Smart Focus	Akıllı Odak
Softness	Yumuşaklık
Split View	Bölünmüş Görünüm
Start Live Take	Canlı Çekimi Başlat
Status	Durum
Storyboard	Storyboard
Studio Lighting	Stüdyo Işığı
Studio Workspace	Stüdyo Çalışma Alanı
Subject not analysed yet	Konu henüz analiz edilmedi
Suggestions	Öneriler
Timeline Markers	Zaman Çizelgesi İşaretçileri
To	Hedef
To Shots	Çekimlere
Transitions	Geçişler
Transparent PNG	Şeffaf PNG
Type	Tür
Ultimate Edition	Ultimate Edition
Wall avoidance is active on this camera.	Bu kamerada duvardan kaçınma açık.
Whip Pan	Hızlı Pan
Rebuild Backdrop	Fonu Yeniden Oluştur
Rebuild Podium	Podyumu Yeniden Oluştur
Add a studio backdrop	Stüdyo fonu ekle
Add camera movement	Kamera hareketi ekle
Build the lighting	Işığı kur
Generate a camera	Kamera oluştur
Render a transparent PNG	Şeffaf PNG render al
Select your product	Ürününüzü seçin
First Steps	İlk Adımlar
16:9 YouTube	16:9 YouTube
1:1 Instagram	1:1 Instagram
2.39:1 Frame	2.39:1 Kadraj
4:5 Instagram Portrait	4:5 Instagram Dikey
9:16 Reels / TikTok	9:16 Reels / TikTok
Acceleration	Hızlanma
Action Preset	Aksiyon Ön Ayarı
Add Music to Timeline	Müziği Zaman Çizelgesine Ekle
Add to Shot Manager	Çekim Yöneticisine Ekle
Advanced Positioning	Gelişmiş Konumlandırma
Aim With Constraints	Kısıtlamalarla Hedefle
Also Set Frame Rate	Kare Hızını da Ayarla
Amount	Miktar
Analysis Details	Analiz Ayrıntıları
Anamorphic Streaks	Anamorfik Çizgiler
Animate Each Camera	Her Kamerayı Canlandır
Animate Hero Camera	Kahraman Kamerayı Canlandır
Apply Compositor Look	Compositor Görünümünü Uygula
Arc	Yay
Aspect Guide	En-Boy Kılavuzu
Backdrop	Fon
Backdrop Color	Fon Rengi
Base Shot	Temel Çekim
Beats	Vuruş
Blade Rotation	Bıçak Dönüşü
Blades	Diyafram Bıçakları
Bloom	Bloom
Bokeh Ratio	Bokeh Oranı
Bounce	Yansıma
Build Studio Lighting	Stüdyo Işığını Kur
Camera	Kamera
Camera A	Kamera A
Camera B	Kamera B
Camera Distance	Kamera Mesafesi
Camera Format	Kamera Formatı
Cameras	Kameralar
Cards	Kartlar
Category	Kategori
Center	Merkez
Check Every	Kontrol Aralığı
Chromatic Aberration	Renk Sapması
Cinematic Contrast	Sinematik Kontrast
Color Grade	Renk Düzenleme
Columns	Sütun
Commercial Style	Reklam Stili
Coverage	Kapsam
Curve Radius	Kavis Yarıçapı
Curve Segments	Kavis Bölümleri
Custom Focal Length	Özel Odak Uzaklığı
Custom Margins	Özel Kenar Boşlukları
Custom Overlay	Özel Katman
Custom Placement	Özel Yerleşim
Cut Every	Kesme Sıklığı
Decay	Sönümlenme
Deceleration	Yavaşlama
Denoise	Gürültü Giderme
Detected Tempo	Algılanan Tempo
Diagonal	Çapraz
Direction	Yön
Distance	Mesafe
DoF Preset	Alan Derinliği Ön Ayarı
Duration	Süre
Ease In	Yavaş Başla
Ease Out	Yavaş Bitir
Elevation	Yükseklik Açısı
Enable Effects	Efektleri Aç
End	Bitiş
Engine	Motor
Existing Animation	Mevcut Animasyon
Export Folder	Dışa Aktarma Klasörü
Extend Scene Range	Sahne Aralığını Uzat
F-Stop	F Değeri
Film Grain	Film Greni
Film Shot	Film Çekimi
Fit	Sığdırma
Fit Scene to Music	Sahneyi Müziğe Uydur
Flip Spiral Vertically	Spirali Dikey Çevir
Focal Length	Odak Uzaklığı
Focus	Odak
Focus Distance	Odak Mesafesi
Focus Object	Odak Nesnesi
Follow Animated Subject	Hareketli Konuyu Takip Et
Frame	Kare
Frames per Shot	Çekim Başına Kare
Frequency	Frekans
Generate 4-Camera Coverage	4 Kameralı Kapsam Oluştur
Glow	Parlama
Golden Triangle	Altın Üçgen
Grade	Renk Tonu
Gradient	Gradyan
Halation	Halasyon
Halo	Hale
Halo Size	Hale Boyutu
Harmonious Triangle	Uyumlu Üçgen
Height	Yükseklik
Hero Angle	Kahraman Açısı
Highlight Control	Parlak Alan Kontrolü
Horizontal Angle	Yatay Açı
Horizontal Flares	Yatay Parlamalar
Horizontal Framing	Yatay Kadraj
Horizontal Margin	Yatay Boşluk
Images	Görseller
Include Children	Alt Nesneleri Dahil Et
Intensity	Yoğunluk
Keep Framing	Kadrajı Koru
Keep Podium	Podyumu Koru
Keep Setups	Kurulumları Sakla
Keep Subject Size	Konu Boyutunu Koru
Keep Subject in Focus	Konuyu Odakta Tut
Lens	Lens
Lens Distortion	Lens Bozulması
Lens Preset	Lens Ön Ayarı
Light Color	Işık Rengi
Light Distance	Işık Mesafesi
Light Power	Işık Gücü
Lighting	Işık
Limit Frame Range	Kare Aralığını Sınırla
Live Preview	Canlı Önizleme
Loop	Döngü
Macros	Makrolar
Mark as Rendered	Render Alındı Olarak İşaretle
Mirror	Ayna
Motion Intensity	Hareket Yoğunluğu
Mouse	Fare
Movement	Hareket
Movement Distance	Hareket Mesafesi
Music	Müzik
Music Start	Müzik Başlangıcı
Name	Ad
Not Selectable	Seçilemez
Note	Not
Options	Seçenekler
Output	Çıktı
Oval Bokeh	Oval Bokeh
Overlay Color	Katman Rengi
Path Curve	Yol Eğrisi
Podium Color	Podyum Rengi
Position	Konum
Precision	Hassasiyet
Preset Name	Ön Ayar Adı
Product Shot	Ürün Çekimi
Production Notes	Prodüksiyon Notları
Products	Ürünler
Rack Duration	Kaydırma Süresi
Rack Start	Kaydırma Başlangıcı
Rack To	Kaydırma Hedefi
Randomness	Rastgelelik
Remove Shot Markers	Çekim İşaretçilerini Kaldır
Render	Render
Render Status	Render Durumu
Replace Previous CCA Rig	Önceki CCA Rig'inin Yerine
Resolution %	Çözünürlük %
Reverse	Ters Çevir
Roll	Yatış
Rotation	Dönüş
Roughness	Pürüzlülük
Safe Areas	Güvenli Alanlar
Samples	Örnek Sayısı
Second Character	İkinci Karakter
Section	Bölüm
Seed	Tohum
Self Illumination	Kendi Işıması
Sensitivity	Hassasiyet
Sensor Fit	Sensör Uyumu
Sensor Height	Sensör Yüksekliği
Sensor Width	Sensör Genişliği
Shadow Softness	Gölge Yumuşaklığı
Shake Duration	Sarsıntı Süresi
Shake Profile	Sarsıntı Profili
Shake Start	Sarsıntı Başlangıcı
Shot Name	Çekim Adı
Shot Type	Çekim Türü
Shutter	Obtüratör
Side	Taraf
Size	Boyut
Size %	Boyut %
Skip Beats	Vuruş Atla
Smart Depth of Field	Akıllı Alan Derinliği
Smoothing	Yumuşatma
Smoothness	Yumuşaklık
Soft Shadow	Yumuşak Gölge
Speed	Hız
Start	Başlangıç
Start Angle	Başlangıç Açısı
Start Frame	Başlangıç Karesi
Start Fresh	Sıfırdan Başla
Stay Above Ground	Zeminin Üstünde Kal
Strength	Güç
Studio Turns With Camera	Stüdyo Kamerayla Döner
Subject Front	Konunun Önü
Subject Size	Konu Boyutu
Target	Hedef
Target Empty	Hedef Boş Nesne
Target Height	Hedef Yüksekliği
Target Object	Hedef Nesne
Thirds	Üçte Bir
Top Color	Üst Renk
Translation	Kaydırma
Update Existing Shot	Mevcut Çekimi Güncelle
Vertical Angle	Dikey Açı
Vertical Framing	Dikey Kadraj
Vertical Margin	Dikey Boşluk
Vignette	Vinyet
Wall Clearance	Duvar Boşluğu
Whip Length	Hızlı Pan Uzunluğu
Whole Animation	Tüm Animasyon
Width	Genişlik
Clockwise / Left	Saat Yönü / Sol
Counter-Clockwise / Right	Saat Yönü Tersi / Sağ
12-Camera Full Coverage	12 Kameralı Tam Kapsam
16-Camera Production Coverage	16 Kameralı Prodüksiyon Kapsamı
4-Camera Product Coverage	4 Kameralı Ürün Kapsamı
8-Camera Product Coverage	8 Kameralı Ürün Kapsamı
105 mm Macro	105 mm Makro
135 mm Telephoto	135 mm Telefoto
14 mm Ultra Wide	14 mm Ultra Geniş
18 mm Wide	18 mm Geniş
24 mm Wide	24 mm Geniş
50 mm Standard	50 mm Standart
85 mm Portrait	85 mm Portre
1080 x 1080 (Square)	1080 x 1080 (Kare)
1080 x 1920 (Vertical)	1080 x 1920 (Dikey)
1.85:1 Flat	1.85:1 Düz
2.39:1 Scope	2.39:1 Sinemaskop
2 Bars	2 Ölçü
4 Bars	4 Ölçü
2 Beats	2 Vuruş
Bar (4 Beats)	Ölçü (4 Vuruş)
Beat	Vuruş
Active Camera	Aktif Kamera
Active Object	Aktif Nesne
Aerial Drone Movement	Hava Drone Hareketi
All Cinematic Cameras	Tüm Sinematik Kameralar
All Shots	Tüm Çekimler
Anamorphic 50 mm (f/2.8, oval bokeh)	Anamorfik 50 mm (f/2.8, oval bokeh)
Anamorphic Film	Anamorfik Film
Approved	Onaylandı
Arc Movement	Yay Hareketi
Architecture 18 mm (f/8)	Mimari 18 mm (f/8)
Auto	Otomatik
Auto (-Y)	Otomatik (-Y)
Automotive Commercial	Otomobil Reklamı
Automotive Detail (135 mm f/4)	Otomobil Detay (135 mm f/4)
Automotive Studio	Otomobil Stüdyosu
Automotive Wide (35 mm f/5.6)	Otomobil Geniş (35 mm f/5.6)
Background Separation	Arka Plan Ayrımı
Black Flag	Siyah Bayrak
Bleach Bypass	Bleach Bypass
Blender Default (36 mm)	Blender Varsayılanı (36 mm)
Bounce + Flag	Yansıtıcı + Bayrak
Bounding Boxes	Sınır Kutuları
Box	Kutu
Camera Sweep	Kamera Süpürmesi
Camera Target	Kamera Hedefi
Catalog Photography	Katalog Fotoğrafçılığı
Center Composition	Merkez Kompozisyon
Center on Frame	Karede Ortala
Centered Symmetrical Hero	Ortalı Simetrik Kahraman
Chase / Pursuit	Kovalamaca / Takip
Cinematic 35 mm (f/2)	Sinematik 35 mm (f/2)
Cinematic Hero Angles	Sinematik Kahraman Açıları
Cinematic Portrait	Sinematik Portre
Circular Orbit	Dairesel Yörünge
Close-Up	Yakın Çekim
Collection	Koleksiyon
Constant Speed	Sabit Hız
Cool Technology	Soğuk Teknoloji
Cosmetic Product Advertisement	Kozmetik Ürün Reklamı
Crane Down	Vinç Aşağı
Crane Up	Vinç Yukarı
Custom Camera Layout	Özel Kamera Düzeni
Custom Empty	Özel Boş Nesne
Custom Resolution	Özel Çözünürlük
Custom Sensor	Özel Sensör
Cyberpunk	Cyberpunk
Cyclorama (3 Walls)	Siklorama (3 Duvar)
Cylinder	Silindir
Deep Focus	Derin Odak
Depth Composition	Derinlik Kompozisyonu
Diagonal Composition	Çapraz Kompozisyon
Dolly In	Dolly İleri
Dolly Out	Dolly Geri
Dramatic Close-Up	Dramatik Yakın Çekim
Dramatic Rim Lighting	Dramatik Kontur Işığı
Dutch Angle	Eğik Açı
Dynamic Perspective	Dinamik Perspektif
Earthquake	Deprem
Ease In & Out	Yavaş Başla ve Bitir
Electronic Product Showcase	Elektronik Ürün Vitrini
End on Frame	Karede Bitir
Establishing Shot	Açılış Çekimi
Explosion Impact	Patlama Etkisi
Extend	Uzat
Extreme Close-Up	Aşırı Yakın Çekim
Extreme Wide Shot	Aşırı Geniş Çekim
Fast (Workbench)	Hızlı (Workbench)
Film Cinematography	Film Sinematografisi
Film Noir	Kara Film
Film Production (Scope)	Film Prodüksiyonu (Sinemaskop)
First Frame	İlk Kare
Floating Product Shot	Havada Ürün Çekimi
Focus Pull	Odak Çekme
Front Product Shot	Önden Ürün Çekimi
Full Frame 35 mm Photo	Tam Kare 35 mm Fotoğraf
Geometry	Geometri
Golden Ratio	Altın Oran
Golden Spiral	Altın Spiral
Handheld Documentary	Elde Belgesel
Handheld Movement	Elde Kamera Hareketi
Hero Reveal	Kahraman Açılışı
Hexagon	Altıgen
High Angle Shot	Üst Açı Çekimi
High Three-Quarter Hero	Yüksek Üç Çeyrek Kahraman
High-Key Studio	High-Key Stüdyo
Hollywood Action	Hollywood Aksiyon
Hollywood Beauty	Hollywood Güzellik
Horizontal	Yatay
Horror	Korku
Horror Suspense	Korku Gerilim
Impact Hit	Darbe
In Progress	Devam Ediyor
Industrial Product Showcase	Endüstriyel Ürün Vitrini
Instagram Post	Instagram Gönderisi
Instagram Reels	Instagram Reels
Jewelry Photography	Mücevher Fotoğrafçılığı
Keep Subject Sharp	Konuyu Net Tut
Leading Lines	Yönlendiren Çizgiler
Leading Lines Composition	Yönlendiren Çizgiler Kompozisyonu
Left	Sol
Low Angle Hero Shot	Alt Açı Kahraman Çekimi
Low Front Hero	Alçak Önden Kahraman
Low-Key Studio	Low-Key Stüdyo
Luxury Commercial	Lüks Reklam
Luxury Product Advertisement	Lüks Ürün Reklamı
Luxury Product Studio	Lüks Ürün Stüdyosu
Macro Detail	Makro Detay
Macro Detail Shot	Makro Detay Çekimi
Manual	Manuel
Manual Distance	Manuel Mesafe
Medium Close-Up	Orta Yakın Çekim
Medium Shot	Orta Çekim
Medium Wide Shot	Orta Geniş Çekim
Metallic Product Lighting	Metalik Ürün Işığı
Middle Frame	Orta Kare
Minimal Product Commercial	Minimal Ürün Reklamı
Minimal Studio Shot	Minimal Stüdyo Çekimi
Moonlight	Ay Işığı
Negative Space	Negatif Alan
Neutral	Nötr
New Action	Yeni Action
Noir Monochrome	Noir Siyah-Beyaz
None	Yok
Not Yet Rendered	Henüz Render Alınmamış
Object Focus	Nesneye Odak
Orbit + Crane	Yörünge + Vinç
Orbit 180°	180° Yörünge
Orbit 360°	360° Yörünge
Orbit 90°	90° Yörünge
Over-the-Shoulder	Omuz Üstü
Pan + Tilt	Pan + Tilt
Parallax Movement	Paralaks Hareketi
Pedestal Down	Pedestal Aşağı
Pedestal Up	Pedestal Yukarı
Platform	Platform
Point of View	Bakış Açısı
Portrait (85 mm f/1.8)	Portre (85 mm f/1.8)
Premium Product Hero	Premium Ürün Kahramanı
Premium Technology Commercial	Premium Teknoloji Reklamı
Product Advertising	Ürün Reklamcılığı
Product Beauty Shot	Ürün Güzellik Çekimi
Product Cinematography	Ürün Sinematografisi
Product Commercial	Ürün Reklamı
Product Macro (105 mm f/5.6)	Ürün Makro (105 mm f/5.6)
Product Macro Focus	Ürün Makro Odak
Product Showcase	Ürün Vitrini
Product Standard (85 mm f/8)	Ürün Standart (85 mm f/8)
Product Turntable Shot	Döner Tabla Ürün Çekimi
Pull Back	Geri Çekil
Push In	İleri İt
Ready to Render	Render'a Hazır
Rear Product Shot	Arkadan Ürün Çekimi
Rendered	Render Alındı
Replace Channels	Kanalları Değiştir
Resolution	Çözünürlük
Reveal Shot	Açılış Çekimi
Right	Sağ
Rotating Product Presentation	Dönen Ürün Sunumu
Round Studio (360°)	Yuvarlak Stüdyo (360°)
Rule of Thirds	Üçte Bir Kuralı
Running Camera	Koşan Kamera
Scene Engine	Sahne Motoru
Scene Render Engine	Sahne Render Motoru
Selected	Seçili
Selected Objects	Seçili Nesneler
Selected Shot	Seçili Çekim
Shot Manager Cameras	Çekim Yöneticisi Kameraları
Side Hero	Yandan Kahraman
Side Product Shot	Yandan Ürün Çekimi
Slow Cinematic Rotation	Yavaş Sinematik Dönüş
Smart Auto Focus	Akıllı Otomatik Odak
Soft Pastel	Yumuşak Pastel
Softbox Commercial	Softbox Reklam
Solve Distance	Mesafeyi Hesapla
Solve Focal Length	Odak Uzaklığını Hesapla
Standoff	Karşı Karşıya
Start on Frame	Karede Başla
Steadicam Movement	Steadicam Hareketi
Steps	Basamaklı
Subtle Cinematic Movement	Hafif Sinematik Hareket
Super 35 (generic)	Super 35 (genel)
Sweep (L-Curve)	Sweep (L-Kavis)
Symmetrical Composition	Simetrik Kompozisyon
Symmetry	Simetri
Teal & Orange	Turkuaz ve Turuncu
Three-Point Studio	Üç Noktalı Stüdyo
Three-Quarter Product View	Üç Çeyrek Ürün Görünümü
To Do	Yapılacak
Top Product Shot	Üstten Ürün Çekimi
Tracking Composition	Takip Kompozisyonu
Tracking Shot	Takip Çekimi
Truck Left	Sola Kaydır
Truck Right	Sağa Kaydır
Vehicle Camera Vibration	Araç Kamera Titreşimi
Vertical	Dikey
Walking Camera	Yürüyen Kamera
Warm Luxury	Sıcak Lüks
Watch Commercial	Saat Reklamı
White Bounce	Beyaz Yansıtıcı
Wide Environmental Hero	Geniş Ortam Kahramanı
Wide Shot	Geniş Çekim
World	Dünya
All options in the panels go back to their defaults. Cameras, lights and everything else in the scene stay as they are.	Panellerdeki tüm seçenekler varsayılan değerlerine döner. Kameralar, ışıklar ve sahnedeki diğer her şey olduğu gibi kalır.
Anamorphic look on '{cam}': {w} x {h}.	'{cam}' kamerasına anamorfik görünüm verildi: {w} x {h}.
Animated subject - rigs will follow it	Hareketli konu - rig'ler onu takip edecek
Are you sure? All changes made with Cinematic Camera Pro in this Blender project will be reset and deleted, and the project will return to how it was before.	Emin misin? Bu Blender projesinde Cinematic Camera Pro ile yapılan tüm değişiklikler sıfırlanacak ve silinecek; proje eski haline dönecek.
Camera '{cam}' created from the view ({lens:.0f} mm).	'{cam}' kamerası görünümden oluşturuldu ({lens:.0f} mm).
Cards sit beside the product outside the frame. White brightens the shadow side, black adds contrast.	Kartlar ürünün yanında, kadrajın dışında durur. Beyaz gölgeli tarafı aydınlatır, siyah kontrast katar.
Cuts follow the Shots timeline markers.	Kesmeler Çekimler bölümündeki zaman çizelgesi işaretçilerini izler.
Demo scene '{scene}' ready. Your scene '{old}' was not changed.	'{scene}' demo sahnesi hazır. '{old}' sahneniz değiştirilmedi.
EDL and XML for Premiere Pro and DaVinci Resolve, FCPXML for Final Cut Pro.	Premiere Pro ve DaVinci Resolve için EDL ve XML, Final Cut Pro için FCPXML.
Each format is framed again so the subject keeps its size.	Her format yeniden kadrajlanır, böylece konu aynı boyutta kalır.
Each shot is rendered with its own camera and frames into export folder / renders / <shot>.	Her çekim kendi kamerası ve kareleriyle dışa aktarma klasörü / renders / <çekim> içine render alınır.
Edit lists written: {files}	Kurgu listeleri yazıldı: {files}
Every product gets the same camera style, lighting and backdrop and is rendered to its own image.	Her ürüne aynı kamera stili, ışık ve fon uygulanır ve her biri ayrı bir görsel olarak render alınır.
FBX exporter unavailable - enable the 'FBX format' add-on	FBX aktarıcı yok - 'FBX format' eklentisini etkinleştirin
Find a nice angle in the viewport and turn it into a rigged camera.	Viewport'ta güzel bir açı bulun ve onu rig'li bir kameraya dönüştürün.
Flares skipped: {err}	Parlamalar atlandı: {err}
For interiors: on every frame where a wall or object blocks the view, the camera moves in front of it.	İç mekânlar için: bir duvarın ya da nesnenin görüşü kapattığı her karede kamera onun önüne geçer.
Live preview needs an active Cinematic camera.	Canlı önizleme için aktif bir Sinematik kamera gerekir.
Needs an active Cinematic camera.	Aktif bir Sinematik kamera gerekir.
Needs at least two cameras (generate coverage or add shots).	En az iki kamera gerekir (kapsam oluşturun ya da çekim ekleyin).
Numbered images all around the product for web shops and 360° viewers.	Web mağazaları ve 360° görüntüleyiciler için ürünün etrafında numaralı görseller.
Playback starts and the mouse moves the camera like a handheld operator; the wheel dollies. Esc or right-click stops.	Oynatma başlar ve fare kamerayı elde çeken bir operatör gibi hareket ettirir; tekerlek yaklaştırır. Esc ya da sağ tık durdurur.
Playback starts; press 1-9 to cut, Esc to finish. Cuts become timeline markers.	Oynatma başlar; kesmek için 1-9, bitirmek için Esc. Kesmeler zaman çizelgesi işaretçisi olur.
Podium '{name}' added under the subject.	'{name}' podyumu konunun altına eklendi.
Project reset: {objects} add-on object(s) removed, {settings} setting(s) restored, {cams} camera(s) given back.	Proje sıfırlandı: {objects} eklenti nesnesi silindi, {settings} ayar geri yüklendi, {cams} kamera eski haline döndü.
RECORDING  mouse: move the camera  |  wheel: dolly  |  Esc / right-click: stop	KAYIT  fare: kamerayı hareket ettir  |  tekerlek: yaklaş/uzaklaş  |  Esc / sağ tık: durdur
Recorded {n} frame(s) of live camera movement.	{n} karelik canlı kamera hareketi kaydedildi.
Removed {n} card(s).	{n} kart kaldırıldı.
Removed {n} podium(s).	{n} podyum kaldırıldı.
Removed: cameras and rigs, lights, backdrops, podiums, cards, shots, timeline cuts, music strips and Cinematic FX. Restored: render, frame and colour settings the add-on changed, and your own cameras.\nYour own objects, materials and animation are kept. Ctrl+Z still brings everything back.	Silinecekler: kameralar ve rig'ler, ışıklar, fonlar, podyumlar, kartlar, çekimler, zaman çizelgesi kesmeleri, müzik şeritleri ve Sinematik Efekt. Geri yüklenecekler: eklentinin değiştirdiği render, kare ve renk ayarları ile kendi kameralarınız.\nKendi nesneleriniz, malzemeleriniz ve animasyonlarınız korunur. Ctrl+Z ile her şeyi yine geri alabilirsiniz.
Render started: {n} item(s).	Render başladı: {n} öğe.
Rendered {n} item(s) to {folder}	{n} öğe şuraya render alındı: {folder}
Shot names, camera and frame are written on every frame; music on the timeline is included.	Çekim adları, kamera ve kare numarası her kareye yazılır; zaman çizelgesindeki müzik de eklenir.
The podium goes under the product; the backdrop moves down with it.	Podyum ürünün altına yerleşir; fon da onunla birlikte aşağı iner.
The product on a transparent background with its soft shadow, ready for online shops. Rendered with Cycles.	Ürün, yumuşak gölgesiyle birlikte şeffaf arka planda; online mağazalar için hazır. Cycles ile render alınır.
Then review the shots in Shots, fine-tune Lens & Focus and render.	Sonra çekimleri Çekimler bölümünde inceleyin, Lens ve Odak ayarlarını ince ayarlayın ve render alın.
This camera orbits: use 'Round Studio (360°)' so the backdrop stays behind the subject from every angle.	Bu kamera konunun etrafında dönüyor: fonun her açıdan konunun arkasında kalması için 'Yuvarlak Stüdyo (360°)' kullanın.
Tip: with an active camera the backdrop opens towards it and fills the frame.	İpucu: aktif bir kamera varken fon ona doğru açılır ve kadrajı doldurur.
Uses Start Frame, Duration and mode from Camera Movement. The camera keeps looking at the subject.	Kamera Hareketi'ndeki Başlangıç Karesi, Süre ve modu kullanır. Kamera konuya bakmaya devam eder.
Wide 2.39:1 cinema frame, oval bokeh and horizontal light flares in one click.	Tek tıkla geniş 2.39:1 sinema kadrajı, oval bokeh ve yatay ışık parlamaları.
Writes storyboard.html (print to PDF from the browser) and storyboard_sheet.png.	storyboard.html (tarayıcıdan PDF olarak yazdırın) ve storyboard_sheet.png dosyalarını yazar.
Your existing compositor nodes are preserved.	Mevcut compositor düğümleriniz korunur.
{n} card(s) placed.	{n} kart yerleştirildi.
{n} product(s) found	{n} ürün bulundu
{n} product(s) rendered to {folder}	{n} ürün şuraya render alındı: {folder}
{n} setting(s) back to default.	{n} ayar varsayılana döndü.
{ok} of {n} product(s) rendered to {folder}. Failed: {failed}	{n} üründen {ok} tanesi şuraya render alındı: {folder}. Başarısız: {failed}
Add a whip-pan transition between the selected shot and the next one in the Shot Manager	Çekim Yöneticisi'nde seçili çekim ile sonraki çekim arasına hızlı pan geçişi ekler
Add reproducible procedural shake on the camera's delta channels (removable)	Kameranın delta kanallarına tekrarlanabilir prosedürel sarsıntı ekler (kaldırılabilir)
Add the Cinematic FX node group in front of the compositor output (existing nodes are kept)	Sinematik Efekt düğüm grubunu compositor çıktısının önüne ekler (mevcut düğümler korunur)
Analyse the subject: dimensions, orientation, proportions and focus point	Konuyu analiz eder: boyutlar, yön, oranlar ve odak noktası
Analyse, frame a hero camera, add DoF, guides and matching studio lighting	Analiz eder, kahraman kamerayı kadrajlar, alan derinliği, kılavuzlar ve uygun stüdyo ışığı ekler
Anamorphic look: 2.39:1 frame, oval bokeh and horizontal flares in one step	Anamorfik görünüm: tek adımda 2.39:1 kadraj, oval bokeh ve yatay parlamalar
Animate a rack focus from the subject to the 'Rack To' object using the rig's focus empty	Rig'in odak nesnesiyle konudan 'Kaydırma Hedefi' nesnesine odak kaydırması canlandırır
Animate the active camera rig with the selected cinematic movement	Aktif kamera rig'ini seçili sinematik hareketle canlandırır
Animate the camera from pose A to pose B with the easing from the Animation panel	Kamerayı Animasyon panelindeki yumuşatmayla A pozundan B pozuna canlandırır
Append one shot per cut to the shot list	Her kesme için çekim listesine bir çekim ekler
Apply a focal length from the lens library to the active camera	Lens kütüphanesinden bir odak uzaklığını aktif kameraya uygular
Apply a practical lens preset (focal length, aperture, bokeh) to the active camera	Pratik bir lens ön ayarını (odak uzaklığı, diyafram, bokeh) aktif kameraya uygular
Apply the camera format (sensor size and fit) to the active camera	Kamera formatını (sensör boyutu ve uyumu) aktif kameraya uygular
Apply the guide toggles to the active camera	Kılavuz seçeneklerini aktif kameraya uygular
Apply the motion blur settings to the scene's render settings	Hareket bulanıklığı ayarlarını sahnenin render ayarlarına uygular
Build the chosen lighting setup around the analysed subject	Seçili ışık kurulumunu analiz edilen konunun çevresine kurar
Check every frame for walls between subject and camera and move the camera in front of them	Her karede konu ile kamera arasındaki duvarları kontrol eder ve kamerayı onların önüne taşır
Close this window without changing anything	Hiçbir şeyi değiştirmeden bu pencereyi kapatır
Configure depth of field on the active camera from the chosen focus mode and preset	Seçili odak moduna ve ön ayara göre aktif kameranın alan derinliğini ayarlar
Copy all user presets and the current settings into the export folder	Tüm kullanıcı ön ayarlarını ve mevcut ayarları dışa aktarma klasörüne kopyalar
Create (or switch to) the Cinematic Studio workspace: viewport, camera preview, timeline and tools	Sinematik Stüdyo çalışma alanını oluşturur (ya da ona geçer): viewport, kamera önizlemesi, zaman çizelgesi ve araçlar
Create (or update) a professionally framed camera rig for the chosen shot	Seçili çekim için profesyonelce kadrajlanmış bir kamera rig'i oluşturur (ya da günceller)
Create a camera that follows an animated subject (tracking rig parented to the subject)	Hareketli bir konuyu takip eden kamera oluşturur (konuya bağlı takip rig'i)
Create a shot from the active scene camera	Aktif sahne kamerasından bir çekim oluşturur
Create an editable curve that starts at the camera and arcs around the subject	Kameradan başlayıp konunun etrafında kıvrılan düzenlenebilir bir eğri oluşturur
Create camera-binding timeline markers for every shot (your own markers are kept)	Her çekim için kameraya bağlı zaman çizelgesi işaretçileri oluşturur (kendi işaretçileriniz korunur)
Create the 360° spin and render it as numbered PNG images	360° dönüşü oluşturur ve numaralı PNG görseller olarak render alır
Cut between cameras live: playback runs, keys 1-9 cut to a camera, Esc or right-click finishes	Kameralar arasında canlı keser: oynatma sürerken 1-9 tuşları kameraya geçer, Esc ya da sağ tık bitirir
Cut to the given camera at the current frame (same as a live cut)	Mevcut karede verilen kameraya keser (canlı kesmeyle aynı)
Delete the active Cinematic camera and its rig controls (only add-on objects)	Aktif Sinematik kamerayı ve rig kontrollerini siler (yalnızca eklenti nesneleri)
Delete the selected shot (optionally also its Cinematic camera rig)	Seçili çekimi siler (isteğe bağlı olarak Sinematik kamera rig'ini de)
Delete the selected user preset file	Seçili kullanıcı ön ayar dosyasını siler
Detect the beat of a music file and cut between the cameras on the beat	Bir müzik dosyasının ritmini bulur ve vuruşlarda kameralar arasında keser
Draw the active camera's animated path as an editable-reference curve (CP Camera Paths)	Aktif kameranın hareket yolunu referans eğrisi olarak çizer (CP Camera Paths)
Duplicate the selected preset (built-in presets become editable user copies)	Seçili ön ayarı çoğaltır (yerleşik ön ayarlar düzenlenebilir kullanıcı kopyası olur)
Duplicate the selected shot together with a copy of its camera (same rig parent)	Seçili çekimi kamerasının bir kopyasıyla birlikte çoğaltır
Export cameras to FBX using Blender's FBX exporter (file existence is verified)	Kameraları Blender'ın FBX aktarıcısıyla FBX olarak dışa aktarır (dosyanın oluştuğu doğrulanır)
Export the selected preset to a JSON file	Seçili ön ayarı JSON dosyası olarak dışa aktarır
Floating Cinematic Camera quick menu	Yüzen Sinematik Kamera hızlı menüsü
Generate a full multi-camera coverage set around the subject	Konunun etrafında tam bir çoklu kamera kapsamı oluşturur
Generate an action-scene camera (shot, movement and shake) for the active subject	Aktif konu için aksiyon sahnesi kamerası oluşturur (çekim, hareket ve sarsıntı)
Generate classic two-person dialogue coverage: master, two over-the-shoulders and two singles	Klasik iki kişilik diyalog kapsamı oluşturur: genel, iki omuz üstü ve iki tekli çekim
Hide or restore the scene's other (non-add-on) lights. Nothing is deleted	Sahnenin diğer (eklentiye ait olmayan) ışıklarını gizler ya da geri getirir. Hiçbir şey silinmez
Import a preset JSON file (validated; existing presets are not overwritten unless asked)	Bir ön ayar JSON dosyası içe aktarır (doğrulanır; istenmedikçe mevcut ön ayarların üzerine yazılmaz)
Lay the shots end to end in list order, set the scene range and create camera-switch markers	Çekimleri liste sırasıyla art arda dizer, sahne aralığını ayarlar ve kamera geçiş işaretçileri oluşturur
Load the selected preset into the panel settings	Seçili ön ayarı panel ayarlarına yükler
Make a 360° spin: one frame per angle (24/36/72), optionally with the studio turning along	360° dönüş yapar: her açı için bir kare (24/36/72), isteğe bağlı olarak stüdyo da birlikte döner
Make the selected shot's camera the active scene camera	Seçili çekimin kamerasını aktif sahne kamerası yapar
Make this camera the scene camera and look through it	Bu kamerayı sahne kamerası yapar ve ondan bakar
Move the camera along the chosen curve while it keeps looking at the subject	Kamerayı seçili eğri boyunca taşır; kamera konuya bakmaya devam eder
Move the camera to the stored pose (to check or adjust it)	Kamerayı kayıtlı poza taşır (kontrol etmek ya da ayarlamak için)
Open a folder inside the export folder in the system file browser	Dışa aktarma klasöründeki bir klasörü sistemin dosya gezgininde açar
Open a ready-made demo in a new scene: product, podium, backdrop, lighting, camera and movement	Yeni bir sahnede hazır demo açar: ürün, podyum, fon, ışık, kamera ve hareket
Place a white bounce card and/or a black flag beside the subject, outside the camera's view	Konunun yanına, kamera görüşünün dışına beyaz yansıtıcı ve/veya siyah bayrak yerleştirir
Preview the shot: its camera, its frame range as preview range, camera view	Çekimi önizler: kamerası, kare aralığı önizleme aralığı olarak ve kamera görünümü
Put a podium under the subject (an existing backdrop is lowered to stand under it)	Konunun altına podyum koyar (mevcut fon onun altına iner)
Put a seamless studio backdrop behind the subject, opening towards the active camera	Konunun arkasına aktif kameraya doğru açılan kesintisiz bir stüdyo fonu koyar
Re-analyse the subject and re-solve the active Cinematic camera with its own shot settings	Konuyu yeniden analiz eder ve aktif Sinematik kamerayı kendi çekim ayarlarıyla yeniden hesaplar
Re-frame the active Cinematic camera following the selected composition rule	Aktif Sinematik kamerayı seçili kompozisyon kuralına göre yeniden kadrajlar
Record the camera live with the mouse during playback (left/right/up/down and wheel). Esc stops	Oynatma sırasında kamerayı fareyle canlı kaydeder (sol/sağ/yukarı/aşağı ve tekerlek). Esc durdurur
Redo the step that was undone (same as Ctrl+Shift+Z)	Geri alınan adımı yineler (Ctrl+Shift+Z ile aynı)
Reload the preset library from disk	Ön ayar kütüphanesini diskten yeniden yükler
Remove everything the add-on created in this project and restore what it changed	Eklentinin bu projede oluşturduğu her şeyi siler ve değiştirdiklerini geri yükler
Remove lights created by this add-on (your own lights are never touched)	Bu eklentinin oluşturduğu ışıkları kaldırır (kendi ışıklarınıza asla dokunulmaz)
Remove the 360° spin (the studio is released in place)	360° dönüşü kaldırır (stüdyo olduğu yerde kalır)
Remove the add-on bounce cards and flags	Eklentinin yansıtıcı kartlarını ve bayraklarını kaldırır
Remove the add-on podium	Eklentinin podyumunu kaldırır
Remove the add-on's FX node and reconnect the original compositor link	Eklentinin efekt düğümünü kaldırır ve orijinal compositor bağlantısını geri kurar
Remove the add-on's backdrop (nothing else is touched)	Eklentinin fonunu kaldırır (başka hiçbir şeye dokunulmaz)
Remove the add-on's shake layers and restore the camera's delta transforms	Eklentinin sarsıntı katmanlarını kaldırır ve kameranın delta dönüşümlerini geri yükler
Remove the invisible shadow-catcher floor	Görünmez gölge yakalayıcı zemini kaldırır
Remove the live / music cut markers (only markers named 'CUT ...')	Canlı / müzik kesme işaretçilerini kaldırır (yalnızca 'CUT ...' adlı işaretçiler)
Remove the rig's movement animation (the camera's own action is untouched)	Rig'in hareket animasyonunu kaldırır (kameranın kendi action'ına dokunulmaz)
Remove the wall-avoidance keys from the camera	Kameradaki duvardan kaçınma anahtar karelerini kaldırır
Rename the selected shot	Seçili çekimi yeniden adlandırır
Rename the selected user preset	Seçili kullanıcı ön ayarını yeniden adlandırır
Render a quick MP4 preview of the timeline with shot names, camera and frame burned in (music included)	Zaman çizelgesinin, üzerine çekim adları, kamera ve kare numarası yazılmış hızlı bir MP4 önizlemesini render alır (müzik dahil)
Render one preview per shot and write a storyboard page (HTML, printable to PDF) and a contact sheet PNG	Her çekim için bir önizleme render alır; storyboard sayfası (HTML, PDF olarak yazdırılabilir) ve PNG temas sayfası yazar
Render the active camera as a PNG with a transparent background and the product's soft shadow	Aktif kamerayı şeffaf arka planlı ve ürünün yumuşak gölgesiyle PNG olarak render alır
Render the active camera in several aspect ratios at once; the subject keeps its size in each	Aktif kamerayı aynı anda birkaç en-boy oranında render alır; konu her birinde aynı boyutta kalır
Render the shots one after another, each with its own camera, frame range and output folder	Çekimleri sırayla, her birini kendi kamerası, kare aralığı ve çıktı klasörüyle render alır
Reorder the selected shot	Seçili çekimin sırasını değiştirir
Reset all plugin effects to their defaults (only the add-on's node group is rebuilt)	Tüm eklenti efektlerini varsayılana döndürür (yalnızca eklentinin düğüm grubu yeniden kurulur)
Run the full product commercial pipeline for the chosen style, validating each step	Seçili stil için tüm ürün reklamı sürecini çalıştırır ve her adımı doğrular
Save the .blend file (or a copy into the export folder)	.blend dosyasını kaydeder (ya da bir kopyasını dışa aktarma klasörüne)
Save the current settings as a user preset	Mevcut ayarları kullanıcı ön ayarı olarak kaydeder
Save the selected shot's camera settings as a preset in the user library	Seçili çekimin kamera ayarlarını kullanıcı kütüphanesine ön ayar olarak kaydeder
Select a control of the active camera rig for manual adjustment	Elle ayar için aktif kamera rig'inin bir kontrolünü seçer
Set every panel option back to its default (nothing in the scene changes)	Tüm panel seçeneklerini varsayılana döndürür (sahnede hiçbir şey değişmez)
Set the render resolution (and optionally frame rate) - other render settings are preserved	Render çözünürlüğünü (ve isteğe bağlı kare hızını) ayarlar - diğer render ayarları korunur
Shoot every product one by one with the same camera style, lighting and backdrop and render each	Her ürünü aynı kamera stili, ışık ve fonla tek tek çeker ve her birini render alır
Split the 3D view and show camera A and camera B side by side (local cameras, no render needed)	3D görünümü böler ve A ile B kameralarını yan yana gösterir (render gerekmez)
Stop the render queue after the current render (press Esc to cancel the running render)	Render kuyruğunu mevcut render'dan sonra durdurur (çalışan render'ı iptal etmek için Esc)
Store the current camera position, aim, lens and roll as pose A or B	Mevcut kamera konumunu, hedefini, lensini ve yatışını A ya da B pozu olarak kaydeder
Switch to the next / previous camera in the scene	Sahnedeki sonraki / önceki kameraya geçer
Toggle the view between comparison cameras A and B	Görünümü karşılaştırma kameraları A ve B arasında değiştirir
Turn depth of field off on the active camera	Aktif kamerada alan derinliğini kapatır
Turn off the preview frame range	Önizleme kare aralığını kapatır
Turn the current viewport angle into a Cinematic camera with a rig (and add it to the shots)	Mevcut viewport açısını rig'li bir Sinematik kameraya dönüştürür (ve çekimlere ekler)
Undo the anamorphic look on the active camera (frame size, bokeh and flares as before)	Aktif kameradaki anamorfik görünümü geri alır (kadraj boyutu, bokeh ve parlamalar eski haline döner)
Undo the last step (same as Ctrl+Z)	Son adımı geri alır (Ctrl+Z ile aynı)
Wrap the active scene camera in a Cinematic rig so movements and shake can drive it.\nThe camera's existing action is kept (fake user), never deleted	Aktif sahne kamerasını Sinematik rig'e sarar, böylece hareketler ve sarsıntı onu yönetebilir.\nKameranın mevcut action'ı korunur (fake user), asla silinmez
Write the shot list as EDL, FCP7 XML and FCPXML for Premiere, DaVinci Resolve and Final Cut Pro	Çekim listesini Premiere, DaVinci Resolve ve Final Cut Pro için EDL, FCP7 XML ve FCPXML olarak yazar
Write the shot list with camera, lens, focus and frame data as JSON	Çekim listesini kamera, lens, odak ve kare bilgileriyle JSON olarak yazar
0 = linear, <0.5 = sharp corners, >=0.5 = smooth curves	0 = doğrusal, <0.5 = keskin köşeler, >=0.5 = yumuşak eğriler
0 = perfectly round bokeh	0 = tam yuvarlak bokeh
0.5 = 180° film shutter	0.5 = 180° film obtüratörü
Add-on lights and backdrop orbit with the camera, so the product appears to turn under constant light	Eklenti ışıkları ve fon kamerayla birlikte döner, böylece ürün sabit ışık altında dönüyormuş gibi görünür
Approximate size of the subject around the custom empty	Özel boş nesnenin çevresindeki konunun yaklaşık boyutu
Blend from the backdrop colour at the floor to a second colour at the top	Zemindeki fon renginden üstteki ikinci renge geçiş yapar
Camera roll (Dutch tilt) added to the preset (degrees)	Ön ayara eklenen kamera yatışı (derece)
Clicks in the viewport go through the backdrop to your model	Viewport'taki tıklamalar fonun içinden modelinize ulaşır
Empty band above/below the subject (fraction of half frame)	Konunun üstünde/altında boş bant (yarım kadrajın oranı)
Empty band left/right of the subject (fraction of half frame)	Konunun solunda/sağında boş bant (yarım kadrajın oranı)
Empty: a 'cinematic_export' folder next to the .blend file (or in your home folder if unsaved)	Boş: .blend dosyasının yanında 'cinematic_export' klasörü (kaydedilmemişse ana klasörünüzde)
Enable DoF focused on the shot's aim point	Çekimin hedef noktasına odaklı alan derinliğini açar
Extra light from the white card (also visible in EEVEE)	Beyaz karttan gelen ek ışık (EEVEE'de de görünür)
Fraction of the range over which the shake fades out	Sarsıntının söndüğü aralık oranı
Frames averaged after recording (0 = raw hand movement)	Kayıttan sonra ortalaması alınan kare sayısı (0 = ham el hareketi)
Frames between checks	Kontroller arasındaki kare sayısı
Gap kept in front of walls, as a fraction of the camera distance	Duvarların önünde bırakılan boşluk (kamera mesafesinin oranı)
Give every camera its shot profile's default movement	Her kameraya çekim profilinin varsayılan hareketini verir
Grow the scene frame range to include the move	Sahne kare aralığını hareketi kapsayacak şekilde uzatır
Higher = the move completes in fewer frames	Yüksek = hareket daha az karede tamamlanır
How gradually the move ramps up	Hareketin ne kadar yavaş hızlanacağı
How gradually the move settles	Hareketin ne kadar yavaş duracağı
Include child objects of the target in the framing	Hedefin alt nesnelerini kadraja dahil eder
Keep each product's camera, lights and backdrop after rendering	Render'dan sonra her ürünün kamerasını, ışıklarını ve fonunu saklar
Keep the product's shadow on a transparent background (Cycles shadow catcher)	Ürünün gölgesini şeffaf arka planda tutar (Cycles gölge yakalayıcı)
Lets the backdrop emit its own colour, e.g. for a clean pure-white background	Fonun kendi rengini yaymasını sağlar, örneğin temiz bembeyaz bir arka plan için
Lights keep pointing at the subject when moved	Işıklar taşındığında konuya yönelmeye devam eder
Move the aim point up/down (fraction of half the subject height)	Hedef noktasını yukarı/aşağı taşır (konu yüksekliğinin yarısının oranı)
Move the camera when changing focal length so the subject keeps its size (changes perspective, not framing)	Odak uzaklığı değişirken kamerayı taşır, böylece konu aynı boyutta kalır (perspektif değişir, kadraj değil)
Multiplier on the solved camera distance	Hesaplanan kamera mesafesinin çarpanı
Offset added to the preset azimuth (degrees)	Ön ayar yatay açısına eklenen fark (derece)
Offset added to the preset elevation (degrees)	Ön ayar yükseklik açısına eklenen fark (derece)
Parent the camera target to the subject so rigs follow its animation	Kamera hedefini konuya bağlar, böylece rig'ler animasyonunu takip eder
Partner for dialogue coverage	Diyalog kapsamı için partner
Ping-pong the move forever (orbits loop seamlessly)	Hareketi sürekli ileri-geri oynatır (yörüngeler kesintisiz döner)
Podium width relative to the product footprint	Podyum genişliği, ürünün taban alanına göre
Radius of the curved cove between floor and walls	Zemin ile duvarlar arasındaki kavisin yarıçapı
Raise the camera if it would go below the subject's base	Kamera konunun tabanının altına inecekse yükseltir
Re-frame the active Cinematic camera whenever a setting changes	Bir ayar değiştiğinde aktif Sinematik kamerayı yeniden kadrajlar
Regenerating the same shot for the same subject updates its rig instead of creating a duplicate	Aynı konu için aynı çekimi yeniden oluşturmak kopya yerine mevcut rig'i günceller
Remove previous live cuts when a new take starts	Yeni çekim başladığında önceki canlı kesmeleri kaldırır
Render the frame range instead of the current frame	Mevcut kare yerine kare aralığını render alır
Replace lights this add-on created for the same subject (your own lights are never touched)	Bu eklentinin aynı konu için oluşturduğu ışıkları değiştirir (kendi ışıklarınıza asla dokunulmaz)
Scale of the backdrop relative to the automatic size	Fonun otomatik boyuta göre ölçeği
Scales light sizes (bigger = softer shadows)	Işık boyutlarını ölçekler (büyük = daha yumuşak gölgeler)
Second object for a rack focus	Odak kaydırma için ikinci nesne
Shot-list markers also switch cameras; remove them while cutting live (they can be rebuilt)	Çekim listesi işaretçileri de kamera değiştirir; canlı keserken kaldırın (yeniden oluşturulabilir)
Soft light spot on the backdrop behind the subject	Fonda, konunun arkasında yumuşak bir ışık lekesi
Subject position in frame, -1 = bottom edge, 1 = top edge	Konunun kadrajdaki konumu, -1 = alt kenar, 1 = üst kenar
Subject position in frame, -1 = left edge, 1 = right edge	Konunun kadrajdaki konumu, -1 = sol kenar, 1 = sağ kenar
Text burned into every frame	Her kareye yazılan metin
Transparent background with shadow instead of the backdrop	Fon yerine gölgeli şeffaf arka plan
Travel as a fraction of the camera-to-subject distance	Kamera-konu mesafesinin oranı olarak hareket miktarı
Turn depth of field on so the oval bokeh shows	Oval bokeh'in görünmesi için alan derinliğini açar
Values above 1 give anamorphic oval bokeh	1'in üzerindeki değerler anamorfik oval bokeh verir
Widen the lens as the camera moves closer, so the subject keeps its size in frame	Kamera yaklaştıkça lensi genişletir, böylece konu kadrajda aynı boyutta kalır
16:9 4K, 25 fps broadcast	16:9 4K, 25 fps yayın
1:1 square, 30 fps	1:1 kare, 30 fps
2.39:1 DCI scope, 24 fps	2.39:1 DCI sinemaskop, 24 fps
45° arc combined with a gentle push	Hafif bir ileri hareketle birleşen 45° yay
9:16 vertical, 30 fps	9:16 dikey, 30 fps
A black card that deepens one side (negative fill) for more contrast	Daha fazla kontrast için bir tarafı koyulaştıran siyah kart (negatif dolgu)
A white card that bounces soft fill light into the shadow side	Gölgeli tarafa yumuşak dolgu ışığı yansıtan beyaz kart
Approved for rendering	Render için onaylandı
Balanced key/fill/rim with background separation	Arka plan ayrımıyla dengeli ana/dolgu/kontur ışığı
Being worked on	Üzerinde çalışılıyor
Blender's default full-frame-width sensor	Blender'ın varsayılan tam kare genişlikli sensörü
Bright, low-contrast, white background	Aydınlık, düşük kontrastlı, beyaz arka plan
Camera descends on a jib arc while staying locked on the subject	Kamera konuya kilitli kalarak vinç yayıyla alçalır
Camera formats, lenses and depth of field	Kamera formatları, lensler ve alan derinliği
Camera left	Kameranın solu
Camera right	Kameranın sağı
Camera rises on a jib arc while staying locked on the subject	Kamera konuya kilitli kalarak vinç yayıyla yükselir
Circular cyclorama all around the subject - for orbits and turntables	Konunun çevresini saran dairesel siklorama - yörüngeler ve döner tablalar için
Floor curving up into one back wall - classic product sweep	Zeminden tek bir arka duvara kıvrılan klasik ürün fonu
Floor, back and side walls with rounded corners	Yuvarlatılmış köşeli zemin, arka ve yan duvarlar
Floor, back and side walls with rounded corners - an infinity studio	Yuvarlatılmış köşeli zemin, arka ve yan duvarlar - sonsuz stüdyo
Every selected top-level object is one product	Seçili her üst düzey nesne bir üründür
Every shot in the list	Listedeki her çekim
Every shot whose status is not Rendered / Approved	Durumu Render Alındı / Onaylandı olmayan her çekim
Every top-level object in a collection is one product	Bir koleksiyondaki her üst düzey nesne bir üründür
Left/right and up/down move where the camera looks	Sol/sağ ve yukarı/aşağı kameranın baktığı yeri taşır
Left/right orbits around the subject, up/down cranes	Sol/sağ konunun etrafında döner, yukarı/aşağı vinç hareketi yapar
Only shots marked 'Ready to Render'	Yalnızca 'Render'a Hazır' işaretli çekimler
Only the selected shot	Yalnızca seçili çekim
Opposite the add-on key light (camera left when there is none)	Eklentinin ana ışığının karşısı (yoksa kameranın solu)
Quick grey preview	Hızlı gri önizleme
Round plinth with a soft top edge	Üst kenarı yumuşak yuvarlak kaide
Six-sided plinth	Altı kenarlı kaide
Square plinth with bevelled edges	Kenarları yuvarlatılmış kare kaide
The scene's own render engine (slower)	Sahnenin kendi render motoru (daha yavaş)
Two round tiers - a premium display stand	İki yuvarlak kat - premium sergi standı
White bounce on the fill side, black flag on the other	Dolgu tarafında beyaz yansıtıcı, diğer tarafta siyah bayrak
Overview and one-click workflow	Genel bakış ve tek tıkla iş akışı
Subject analysis and smart camera generation	Konu analizi ve akıllı kamera oluşturma
Multi-camera coverage and the preset library	Çoklu kamera kapsamı ve ön ayar kütüphanesi
Movements, rigs and camera shake	Hareketler, rig'ler ve kamera sarsıntısı
Non-destructive compositor effects and motion blur	Tahribatsız compositor efektleri ve hareket bulanıklığı
Studio backdrop and subject-aware lighting	Stüdyo fonu ve konuya göre ışık
Guides, analysis and composition rules	Kılavuzlar, analiz ve kompozisyon kuralları
Shot list, timeline markers and preview	Çekim listesi, zaman çizelgesi işaretçileri ve önizleme
Product commercial and film production modes	Ürün reklamı ve film prodüksiyon modları
Output formats, exports and studio workspace	Çıktı formatları, dışa aktarma ve stüdyo çalışma alanı
Nothing to render.	Render alınacak bir şey yok.
Objects	Nesneler
Points	Noktalar
Depth	Derinlik
Radius	Yarıçap
Shape	Biçim
Facing	Yön
End Frame	Bitiş Karesi
Field of view	Görüş açısı
Grade	Renk Tonu
Current	Şu an
Set {slot}	{slot} Pozunu Kaydet
Go to {slot}	{slot} Pozuna Git
{n} cut(s)	{n} kesme
Focus {d} m	Odak {d} m
Sharp {near} m - {far}	Net alan {near} m - {far}
Last analysis: {bpm} BPM, {n} beats	Son analiz: {bpm} BPM, {n} vuruş
Scene: {state}, shutter {v}	Sahne: {state}, obtüratör {v}
on	açık
off	kapalı
Luxury Product	Lüks Ürün
Slow Rotation	Yavaş Dönüş
Warm Luxe	Sıcak Lüks
Nothing to undo.	Geri alınacak bir şey yok.
Nothing to redo.	Yinelenecek bir şey yok.
No products found: choose a collection (or select the products).	Ürün bulunamadı: bir koleksiyon seçin (ya da ürünleri seçin).
Tick at least one format.	En az bir format işaretleyin.
A complete commercial look built around your product in one click.	Ürününüzün etrafına tek tıkla kurulan eksiksiz bir reklam görünümü.
A render queue is already running.	Bir render kuyruğu zaten çalışıyor.
Add Atmosphere	Atmosfer Ekle
Add End Card	Kapanış Kartı Ekle
Add Reflective Floor	Yansıtıcı Zemin Ekle
Add Transitions	Geçiş Ekle
Add the chosen transition at every cut of the shot sequence	Seçilen geçişi çekim dizisinin her kesmesine ekle
Added at every cut of the shot sequence (Generate Shot Sequence first).	Çekim dizisinin her kesmesine eklenir (önce Çekim Dizisi Oluştur'a basın).
After Effects script written: {path}	After Effects betiği yazıldı: {path}
All objects to export are hidden or excluded from the view layer.	Dışa aktarılacak tüm nesneler gizli ya da görünüm katmanının dışında.
Animate the product's parts apart and back together (assemble - explode - hold - reassemble).\nUses the selected parts, or the subject and its child parts. Only delta location is keyed	Ürünün parçalarını ayırıp yeniden birleştiren animasyon (birleşik - dağılma - bekleme - birleşme).\nSeçili parçaları ya da konuyu ve alt parçalarını kullanır. Yalnızca delta konum anahtarlanır
Apply Brand Colours	Marka Renklerini Uygula
Apply Quality	Kaliteyi Uygula
Atmosphere	Atmosfer
Atmosphere added ({n} object(s)).	Atmosfer eklendi ({n} nesne).
Atmosphere removed.	Atmosfer kaldırıldı.
Audio file not found.	Ses dosyası bulunamadı.
Backdrop switched to Round Studio (360°) so every angle sees it.	Her açı görebilsin diye fon Yuvarlak Stüdyo (360°) yapıldı.
Best frame: {f} on '{cam}'.	En iyi kare: {f}, '{cam}' kamerasında.
Both shots need a camera.	İki çekimin de kamerası olmalı.
Brand Kit & End Card	Marka Kiti ve Kapanış Kartı
Brand colours applied to the backdrop and podium.	Marka renkleri fona ve podyuma uygulandı.
Build Studio	Stüdyoyu Kur
Build Studio From Template	Şablondan Stüdyo Kur
Build the whole studio from the template around the product: backdrop, podium, lighting,\nreflective floor, atmosphere, cameras, movement and grade	Şablondaki tüm stüdyoyu ürünün etrafına kur: fon, podyum, ışık,\nyansıtıcı zemin, atmosfer, kameralar, hareket ve renk
Built-in templates cannot be deleted.	Hazır şablonlar silinemez.
Cards are placed relative to the camera: set an active camera first.	Kartlar kameraya göre yerleştirilir: önce aktif bir kamera seçin.
Choose a camera target object.	Bir kamera hedef nesnesi seçin.
Choose a collection in the Target panel.	Hedef panelinde bir koleksiyon seçin.
Choose a curve object for the camera path.	Kamera yolu için bir eğri nesnesi seçin.
Choose a custom empty target.	Özel bir boş (empty) hedef seçin.
Could not access the scene compositor.	Sahnenin compositor'üne erişilemedi.
Create the professional product angle set: hero, front, both three-quarters, profile, catalogue,\ntop, low, detail and rear - each with its own lens - and add them to the shots	Profesyonel ürün açı setini oluştur: kahraman, ön, iki üç-çeyrek, profil, katalog,\nüst, alt, detay ve arka - her biri kendi lensiyle - ve çekimlere ekle
Delete Template	Şablonu Sil
Delete your selected template file	Seçili şablon dosyanızı sil
Dolly Zoom & Speed Ramp	Dolly Zoom ve Hız Rampası
End Card	Kapanış Kartı
End card from frame {f} ({n} layer(s)).	Kapanış kartı {f}. kareden itibaren ({n} katman).
End card removed.	Kapanış kartı kaldırıldı.
Enter a slogan or choose a logo in the Brand Kit first.	Önce Marka Kiti'nde bir slogan girin veya logo seçin.
Enter a template name.	Bir şablon adı girin.
Estimate Render Time	Render Süresini Tahmin Et
Exploded View	Patlatılmış Görünüm
Exploded view needs a product made of at least two parts (select the parts, or use an object with child parts).	Patlatılmış görünüm için ürün en az iki parçadan oluşmalı (parçaları seçin ya da alt parçaları olan bir nesne kullanın).
Exploded view on {n} part(s).	{n} parçada patlatılmış görünüm.
Exploded view removed from {n} part(s).	{n} parçadan patlatılmış görünüm kaldırıldı.
Export to After Effects	After Effects'e Aktar
Export to Unreal (FBX)	Unreal'a Aktar (FBX)
FBX with the cameras for Unreal Engine (Z up, cm scale, baked animation)	Unreal Engine için kameraları içeren FBX (Z yukarı, cm ölçek, pişirilmiş animasyon)
Fade in the logo and slogan over the last frames of the active camera (brand-colour plate behind)	Aktif kameranın son karelerinde logo ve sloganı yavaşça göster (arkada marka renginde plaka)
Find the frame where the product is biggest and fully in view, and render a 1280x720 thumbnail\nwith the title on a brand-colour panel	Ürünün en büyük ve tamamen göründüğü kareyi bul ve başlığı marka renginde panelde olan\n1280x720 küçük resim render et
Glossy floor under the product with a soft fading edge - the 'piano black' commercial reflection	Ürünün altında kenarı yumuşakça kaybolan parlak zemin - reklamlardaki 'piyano siyahı' yansıma
Haze, light beam and dust are all off.	Pus, ışık huzmesi ve toz kapalı.
Hero, front, both three-quarters, profile, catalogue, top, low, detail and rear - lenses and heights chosen like a commercial camera operator would.	Kahraman, ön, iki üç-çeyrek, profil, katalog, üst, alt, detay ve arka - lensler ve yükseklikler bir reklam kameramanı gibi seçildi.
Light shafts look best in Cycles.	Işık huzmeleri en iyi Cycles'ta görünür.
Looping Video	Döngü Video
Make Loop (GIF / MP4)	Döngü Yap (GIF / MP4)
Needs a camera.	Bir kamera gerekli.
Needs an active camera for the end card.	Kapanış kartı için aktif kamera gerekli.
Needs an active camera.	Aktif bir kamera gerekli.
No 360° spin images found. Create the spin and press 'Render Images' first.	360° dönüş görüntüsü bulunamadı. Önce dönüşü oluşturup 'Görüntüleri Render Et'e basın.
No active object. Select a subject first.	Aktif nesne yok. Önce bir konu seçin.
No atmosphere found.	Atmosfer bulunamadı.
No cameras to export.	Dışa aktarılacak kamera yok.
No compositor output node found.	Compositor çıkış düğümü bulunamadı.
No cuts found. Press 'Generate Shot Sequence' first.	Kesme bulunamadı. Önce 'Çekim Dizisi Oluştur'a basın.
No end card found.	Kapanış kartı bulunamadı.
No frame shows the subject.	Hiçbir kare konuyu göstermiyor.
No frames to encode.	Kodlanacak kare yok.
No frames to write.	Yazılacak kare yok.
No reflective floor found.	Yansıtıcı zemin bulunamadı.
No rhythmic onsets were found in the audio.	Seste ritmik vuruş bulunamadı.
No selected objects.	Seçili nesne yok.
No speed ramp found.	Hız rampası bulunamadı.
No storyboard frames were rendered.	Hiç storyboard karesi render edilmedi.
No transitions found.	Geçiş bulunamadı.
Not a Cinematic Camera Assistant preset (missing format tag).	Bir Cinematic Camera Assistant ön ayarı değil (biçim etiketi yok).
Not a Cinematic camera rig.	Bir Sinematik kamera rig'i değil.
Nothing to export.	Dışa aktarılacak bir şey yok.
Original timing restored.	Orijinal zamanlama geri getirildi.
Preset file must contain a JSON object.	Ön ayar dosyası bir JSON nesnesi içermeli.
Preset has no data section.	Ön ayarda veri bölümü yok.
Preset name is missing or invalid.	Ön ayar adı eksik veya geçersiz.
Pro Angle Set	Profesyonel Açı Seti
Pro Angle Set (10 Cameras)	Profesyonel Açı Seti (10 Kamera)
Pull Out	Geri Çek
Put the camera move back to its original timing	Kamera hareketini orijinal zamanlamasına döndür
Reflective Floor	Yansıtıcı Zemin
Reflective Floor & Atmosphere	Yansıtıcı Zemin ve Atmosfer
Reflective floor '{name}' added.	Yansıtıcı zemin '{name}' eklendi.
Reflective floor removed.	Yansıtıcı zemin kaldırıldı.
Remove Atmosphere	Atmosferi Kaldır
Remove End Card	Kapanış Kartını Kaldır
Remove Exploded View	Patlatılmış Görünümü Kaldır
Remove Reflective Floor	Yansıtıcı Zemini Kaldır
Remove Speed Ramp	Hız Rampasını Kaldır
Remove Transitions	Geçişleri Kaldır
Remove every transition (only the keys they added)	Tüm geçişleri kaldır (yalnızca eklenen anahtarlar)
Remove haze, light beam and dust	Pus, ışık huzmesi ve tozu kaldır
Remove the end card	Kapanış kartını kaldır
Remove the exploded-view animation; every part returns exactly to where it was	Patlatılmış görünüm animasyonunu kaldır; her parça tam olarak eski yerine döner
Remove the reflective floor	Yansıtıcı zemini kaldır
Render Quality	Render Kalitesi
Render quality: {q}.	Render kalitesi: {q}.
Render two tiny test frames and estimate how long the full render will take on this computer	İki küçük deneme karesi render edip tam render'ın bu bilgisayarda ne kadar süreceğini tahmin et
SVG logos: export the logo as PNG with a transparent background (Blender cannot place an SVG as an image).	SVG logolar: logoyu şeffaf arka planlı PNG olarak dışa aktarın (Blender SVG'yi görüntü olarak yerleştiremez).
Save as Template	Şablon Olarak Kaydet
Save the current settings and studio pieces as your own template	Mevcut ayarları ve stüdyo öğelerini kendi şablonunuz olarak kaydedin
Select the product's parts (or use a product with child parts). They fly apart, hold, and come back together.	Ürünün parçalarını seçin (ya da alt parçaları olan bir ürün kullanın). Parçalar ayrılır, bekler ve yeniden birleşir.
Set both pose A and pose B first.	Önce hem A hem B pozunu ayarlayın.
Set samples, denoising, bounces and resolution for the chosen quality	Seçilen kalite için örnek sayısı, gürültü giderme, sekme ve çözünürlüğü ayarla
Shot Transitions	Çekim Geçişleri
Skipped: {items}	Atlananlar: {items}
Speed Ramp	Hız Rampası
Speed ramp on frames {a}-{b}.	{a}-{b} karelerinde hız rampası.
Speed ramp: the camera move plays fast, slows right down at the hero moment, then speeds up again.\nThe total length stays the same; the original animation is kept and can be restored	Hız rampası: kamera hareketi hızlı başlar, kahraman anında iyice yavaşlar, sonra yeniden hızlanır.\nToplam süre aynı kalır; orijinal animasyon saklanır ve geri getirilebilir
Studio '{name}' built: {done}.	'{name}' stüdyosu kuruldu: {done}.
Studio Templates	Stüdyo Şablonları
Subject has no measurable geometry.	Konunun ölçülebilir geometrisi yok.
Template deleted.	Şablon silindi.
Template not found.	Şablon bulunamadı.
Template saved: {path}	Şablon kaydedildi: {path}
The FBX exporter is not available. Enable the bundled 'FBX format' add-on in Preferences > Add-ons.	FBX dışa aktarıcı kullanılamıyor. Tercihler > Eklentiler'den 'FBX format' eklentisini açın.
The MP4 was not written.	MP4 yazılamadı.
The active camera has no animation to ramp. Apply a movement first.	Aktif kamerada rampa uygulanacak animasyon yok. Önce bir hareket uygulayın.
The active camera is not a Cinematic rig. Generate or convert a camera first.	Aktif kamera bir Sinematik rig değil. Önce bir kamera oluşturun veya dönüştürün.
The active camera is not a Cinematic rig. Use 'Convert to Cinematic Rig' first.	Aktif kamera bir Sinematik rig değil. Önce 'Sinematik Rig'e Dönüştür'ü kullanın.
The audio is shorter than one second.	Ses bir saniyeden kısa.
The audio is too short to estimate a tempo.	Ses tempo tahmini için çok kısa.
The audio is too short to find a beat.	Ses vuruş bulmak için çok kısa.
The camera is directly above the subject; move it sideways first.	Kamera konunun tam üstünde; önce yana kaydırın.
The camera move is too short for a speed ramp.	Kamera hareketi hız rampası için çok kısa.
The curve has zero length.	Eğrinin uzunluğu sıfır.
The curve needs at least two points.	Eğrinin en az iki noktası olmalı.
The logo image is empty.	Logo görüntüsü boş.
The shot list has no shots with cameras.	Çekim listesinde kamerası olan çekim yok.
The shot list is empty: add shots first.	Çekim listesi boş: önce çekim ekleyin.
There are no cameras to cut between.	Arasında kesme yapılacak kamera yok.
Tick GIF and/or MP4.	GIF ve/veya MP4 işaretleyin.
Transitions removed.	Geçişler kaldırıldı.
Turn the rendered 360° spin images into a looping GIF and/or MP4	Render edilmiş 360° dönüş görüntülerini döngülü GIF ve/veya MP4'e çevir
Unreal FBX written: {path}	Unreal FBX yazıldı: {path}
Unsupported WAV sample size.	Desteklenmeyen WAV örnek boyutu.
Unsupported preset version.	Desteklenmeyen ön ayar sürümü.
Use the brand colours for the backdrop (gradient) and the podium	Marka renklerini fon (geçişli) ve podyum için kullan
Uses the rendered spin images. Animated WebP is not supported by Blender; use the GIF or MP4.	Render edilmiş dönüş görüntülerini kullanır. Animasyonlu WebP Blender'da desteklenmez; GIF veya MP4 kullanın.
Vertigo effect: the camera dollies while the lens zooms the other way, so the product keeps its\nsize and the background stretches or rushes in	Vertigo efekti: kamera ilerlerken lens ters yönde zoom yapar; ürün boyutunu korur,\narka plan uzar ya da üzerine gelir
Volumetric haze, a light beam that shows through it and floating dust around the product	Hacimsel pus, içinde görünen bir ışık huzmesi ve ürünün etrafında süzülen toz
Write an After Effects script (.jsx) that rebuilds the cameras with their animation, zoom and focus	Kameraları animasyon, zoom ve odaklarıyla yeniden kuran bir After Effects betiği (.jsx) yaz
Written: {files}	Yazıldı: {files}
YouTube Thumbnail	YouTube Küçük Resmi
{n} camera angles ready. Switch with the arrows in F7 or the shot list.	{n} kamera açısı hazır. F7'deki oklarla ya da çekim listesinden geçiş yapın.
{n} transition(s) added.	{n} geçiş eklendi.
~{per} per frame, ~{total} for {n} frames	Kare başına ~{per}, {n} kare için ~{total}
0 = mirror, higher = softer, glossier reflection	0 = ayna, yüksek = daha yumuşak, parlak yansıma
Accent	Vurgu
Beam Color	Huzme Rengi
Big 45° key softbox, fill two stops under, top light, twin strip rims and a background light - the classic commercial product setup	45°'de büyük ana softbox, iki stop altında dolgu, tepe ışığı, ikiz şerit kenar ışıkları ve fon ışığı - klasik ürün reklamı kurulumu
Blur	Bulanıklık
Bold Sport (sneakers, drinks)	Güçlü Spor (ayakkabı, içecek)
Brand	Marka
Built-in template	Hazır şablon
Your template	Sizin şablonunuz
Camera pulls back while the lens tightens: the background rushes in behind a subject that keeps its size	Kamera geri çekilirken lens daralır: boyutu değişmeyen ürünün arkasında fon üzerine gelir
Camera pushes in while the lens widens: the subject keeps its size and the background stretches away	Kamera yaklaşırken lens genişler: ürün boyutunu korur, fon uzaklaşıp uzar
Card Length	Kart Süresi
Clean White Catalogue (e-commerce)	Temiz Beyaz Katalog (e-ticaret)
Colour Plate	Renk Plakası
Dip to black between the shots	Çekimler arasında siyaha geçiş
Dip to the brand kit's main colour	Marka kitinin ana rengine geçiş
Dolly Zoom In (Vertigo)	Dolly Zoom İçeri (Vertigo)
Dolly Zoom Out (Vertigo)	Dolly Zoom Dışarı (Vertigo)
Draft	Taslak
Dust	Toz
Estimate	Tahmin
Every part flies away from the product centre	Her parça ürünün merkezinden dışarı uçar
Fade	Geçiş
Fade Through Black	Siyahtan Geçiş
Fade Through Brand Colour	Marka Renginden Geçiş
Fade Through White	Beyazdan Geçiş
Fade to a full-frame plate in the brand's main colour behind the logo	Logonun arkasında marka ana renginde tam kare bir plakaya geçiş
Fast check: 50% size, 32 samples	Hızlı kontrol: %50 boyut, 32 örnek
Flash to white between the shots	Çekimler arasında beyaz flaş
Floating dust specks around the product (0 = none)	Ürünün etrafında süzülen toz zerreleri (0 = yok)
Floor Color	Zemin Rengi
Floor radius relative to the product size (edges fade out softly)	Ürün boyutuna göre zemin yarıçapı (kenarlar yumuşakça kaybolur)
Font	Yazı Tipi
Frames for assemble -> apart -> hold -> back together	Birleşik -> ayrık -> bekleme -> yeniden birleşik için kare sayısı
Frames on each side of the cut	Kesmenin her iki yanındaki kare sayısı
Full size, 128 samples with denoising	Tam boyut, 128 örnek ve gürültü giderme
Full size, 512 samples, more bounces	Tam boyut, 512 örnek, daha fazla sekme
Haze	Pus
How far the parts travel, relative to the product size	Parçaların ürün boyutuna göre ne kadar uzağa gideceği
How many turns the MP4 contains	MP4'ün kaç tur içereceği
How much of the move plays slowed down	Hareketin ne kadarının yavaş oynayacağı
Hero, front, both three-quarters, profile, catalogue, top, low, detail and rear - each with its own lens	Kahraman, ön, iki üç-çeyrek, profil, katalog, üst, alt, detay ve arka - her biri kendi lensiyle
Length	Süre
Light Beam	Işık Huzmesi
Longest side of the GIF in pixels (GIFs get big quickly)	GIF'in uzun kenarı piksel olarak (GIF'ler hızla büyür)
Luxury Dark (watches, jewellery, perfume)	Lüks Koyu (saat, mücevher, parfüm)
MP4 Loops	MP4 Tur Sayısı
Main	Ana
Max Size	En Büyük Boyut
Outwards	Dışa Doğru
PNG (ideally with a transparent background) or JPG	PNG (tercihen şeffaf arka planlı) veya JPG
Parts separate along the product's up axis in their stacking order	Parçalar istif sırasıyla ürünün yukarı ekseni boyunca ayrılır
Pro Product Angle Set (10)	Profesyonel Ürün Açı Seti (10)
Professional Product Commercial	Profesyonel Ürün Reklamı
Quality	Kalite
Re-frame the active camera so the podium's top edge is in view	Podyumun üst kenarı görünsün diye aktif kamerayı yeniden çerçevele
Reframe Camera	Kamerayı Yeniden Çerçevele
Second	İkinci
Slow Part	Yavaş Bölüm
Slow Point	Yavaşlama Noktası
Slow Speed	Yavaş Hız
Soft Beauty (cosmetics, skincare)	Yumuşak Güzellik (kozmetik, cilt bakımı)
Speed during the slow part (0.25 = four times slower)	Yavaş bölümdeki hız (0.25 = dört kat yavaş)
Spin	Dönüş
Spot light that draws a visible shaft through the haze (0 = none)	Pusun içinde görünür bir huzme çizen spot ışık (0 = yok)
Stacked	Üst Üste
Tech Launch (phones, headphones, gadgets)	Teknoloji Lansmanı (telefon, kulaklık, cihaz)
Template	Şablon
Text	Metin
Text on the thumbnail (empty: the slogan, or the product name)	Küçük resimdeki metin (boş: slogan ya da ürün adı)
The camera rolls 90° out of one shot and into the next	Kamera bir çekimden 90° dönerek çıkar ve sonrakine girer
The outgoing shot punches in, the next one lands from a zoom	Çıkan çekim hızla yakınlaşır, sonraki zoom'dan oturur
Title	Başlık
Transition	Geçiş
TTF / OTF font file; empty uses Blender's font	TTF / OTF yazı tipi dosyası; boşsa Blender'ın yazı tipi kullanılır
Volumetric fog density (1 = light commercial haze)	Hacimsel sis yoğunluğu (1 = hafif reklam pusu)
Where in the move the slow motion happens	Ağır çekimin hareketin neresinde olacağı
Zoom Punch	Zoom Vuruşu
Camera tilts up from the ground while rising onto the subject	Kamera yerden yükselirken yukarı bakarak konuya ulaşır
Constant-speed endless orbit (cyclic F-Curve)	Sabit hızlı sonsuz yörünge (döngüsel F-Curve)
Constant-speed seamless 360° loop	Sabit hızlı kesintisiz 360° döngü
Dolly out while rising to reveal surroundings	Yükselerek geri çekil ve çevreyi göster
Fast eased pan that lands on the subject	Konuya yumuşakça oturan hızlı pan
Focus travels from the foreground onto the subject	Odak ön plandan konuya kayar
Full eased revolution around the subject	Konunun etrafında yumuşak tam tur
Gentle push with organic handheld noise layers	Doğal el kamerası titreşimli yumuşak yaklaşma
Half orbit around the subject	Konunun etrafında yarım yörünge
High descending fly-in that curves around the subject	Konunun etrafında kıvrılarak yüksekten alçalan uçuş
Lateral slide with aim locked so the background shifts	Hedef kilitli yana kayma; arka plan kayar
Quarter orbit around the subject	Konunun etrafında çeyrek yörünge
Rig follows the subject and drifts along its forward axis	Rig konuyu takip eder ve ileri ekseni boyunca süzülür
Rig travels straight away from the subject	Rig konudan düz uzaklaşır
Rig travels straight towards the subject	Rig konuya düz yaklaşır
Slow creeping dolly with a slight lens tightening	Hafif lens daralmasıyla yavaş sinsi dolly
Smooth forward glide with a soft floating bob	Yumuşak süzülme hissiyle ileri kayış
Very slow 20° orbit with a subtle push	Hafif yaklaşmalı çok yavaş 20° yörünge
Whole rig lowers vertically without tilting	Tüm rig eğilmeden dikey alçalır
Whole rig rises vertically without tilting	Tüm rig eğilmeden dikey yükselir
Whole rig slides left; framing travels with it (no pan)	Tüm rig sola kayar; çerçeve birlikte gider (pan yok)
Whole rig slides right; framing travels with it (no pan)	Tüm rig sağa kayar; çerçeve birlikte gider (pan yok)
Frame a chosen object	Seçilen bir nesneyi çerçevele
Frame all selected objects together	Tüm seçili nesneleri birlikte çerçevele
Frame around a custom empty	Özel bir boş (empty) etrafında çerçevele
Frame every object of a collection	Bir koleksiyonun tüm nesnelerini çerçevele
Frame the active object	Aktif nesneyi çerçevele
Keep previous actions (fake user) and create new ones	Önceki aksiyonları sakla (sahte kullanıcı) ve yenilerini oluştur
Rewrite only the channels this movement uses	Yalnızca bu hareketin kullandığı kanalları yeniden yaz
Start where the existing animation ends	Mevcut animasyonun bittiği yerden başla
Use the scene's own render engine (slower)	Sahnenin kendi render motorunu kullan (daha yavaş)
Key, fill and rim - the classic baseline	Ana, dolgu ve kenar - klasik temel
Large soft key and fill with a top light	Tepe ışığıyla büyük yumuşak ana ve dolgu
Long strip softboxes for crisp reflection lines	Keskin yansıma çizgileri için uzun şerit softboxlar
Huge overhead scrim and long side strips for clean reflections	Temiz yansımalar için büyük tepe difüzörü ve uzun yan şeritler
Overhead softbox, strip lights and warm background glow	Tepe softbox, şerit ışıklar ve sıcak fon parıltısı
Twin rims carve the silhouette	İkiz kenar ışıkları silueti oyar
Single hard raking key, deep shadows	Tek sert yalayan ana ışık, derin gölgeler
One small key and a rim, no fill	Küçük bir ana ışık ve kenar, dolgu yok
Uncanny under-light with a cold rim	Soğuk kenarlı tekinsiz alttan ışık
Cool high backlight with soft blue fill	Yumuşak mavi dolgulu serin yüksek arka ışık
Saturated cyan/magenta split with orange accent	Turuncu vurgulu doygun camgöbeği/eflatun ayrımı
Butterfly key, clamshell fill, twin kickers	Kelebek ana ışık, istiridye dolgu, ikiz yan ışık
Crisp product with gentle fall-off	Yumuşak düşüşlü net ürün
Tight, evenly lit, everything in focus	Sıkı, eşit aydınlık, her şey netlikte
Straight-on product front, flattering long lens	Düz karşıdan ürün önü, gösterişli uzun lens
Classic 40° catalogue three-quarter showing front and side	Önü ve yanı gösteren klasik 40° katalog üç-çeyreği
Pure profile view of the product	Ürünün saf profil görünümü
Rear three-quarter detail of the product	Ürünün arka üç-çeyrek detayı
Slightly-below angle that makes the product hover	Ürünü havada süzülüyormuş gibi gösteren hafif alt açı
Slightly low three-quarter hero framing with breathing room	Nefes payı bırakan hafif alçak üç-çeyrek kahraman çerçevesi
Near top-down flat-lay composition	Neredeyse tepeden flat-lay kompozisyon
Turntable-ready framing with safe margins	Güvenli kenar paylı döner tabla çerçevesi
Tight detail on the upper front corner	Üst ön köşede sıkı detay
Soft long-lens beauty angle with shallow focus	Sığ odaklı yumuşak uzun lens güzellik açısı
Long lens, low elevation, generous negative space above	Uzun lens, alçak açı, üstte bol boşluk
Perfect centre framing from just below	Hemen alttan kusursuz merkez çerçeve
Dead-centre, level, perfectly square-on	Tam merkez, düz, kusursuz karşıdan
Square-on, level and centred	Karşıdan, düz ve ortalı
Elevated three-quarter that reads the form	Formu okutan yüksek üç-çeyrek
Low wide view so floor lines converge on the subject	Zemin çizgileri konuda birleşsin diye alçak geniş görünüm
Low wide framing so lines converge on the subject	Çizgiler konuda birleşsin diye alçak geniş çerçeve
Low, wide, close for foreground-to-background depth	Ön plandan arka plana derinlik için alçak, geniş, yakın
Centred slightly low with clean margins	Temiz kenar paylarıyla hafif alçak ortalı
Product and commercial photography framings	Ürün ve reklam fotoğrafçılığı çerçeveleri
Narrative shot sizes and angles	Anlatı çekim boyutları ve açıları
Dramatic hero framings	Dramatik kahraman çerçeveleri
Evenly spaced ring of cameras	Eşit aralıklı kamera halkası
Head and shoulders	Baş ve omuzlar
Chest-up framing	Göğüsten yukarı çerçeve
Waist-up narrative framing	Belden yukarı anlatı çerçevesi
Knees-up cowboy framing	Dizden yukarı kovboy çerçevesi
Full subject head to toe	Baştan ayağa tam konu
Eyes / small detail fills the frame	Gözler / küçük detay kareyi doldurur
Subject tiny in a vast environment	Uçsuz bucaksız ortamda minik konu
Small subject in a calm, mostly empty frame	Sakin, çoğu boş karede küçük konu
Small subject with generous empty space	Bol boşluklu küçük konu
Hero small and low in a big world	Büyük dünyada küçük ve alçak kahraman
High, wide location reveal	Yüksek, geniş mekan açılışı
Eye-level wide view as if through a character's eyes	Karakterin gözünden göz hizasında geniş görünüm
Subject on the right third as seen past a partner's shoulder	Partnerin omzunun üzerinden sağ üçte birde konu
Profile framing with leading room ahead	Önünde ilerleme payı bırakan profil çerçevesi
Long-lens profile with leading room	İlerleme paylı uzun lens profil
Looking up to convey power	Güç hissi için aşağıdan bakış
Looking down to diminish the subject	Konuyu küçültmek için yukarıdan bakış
Canted horizon for tension	Gerilim için eğik ufuk
Powerful low-angle frontal hero	Güçlü alçak açılı önden kahraman
Low-angle crane up reveal	Alçak açıdan vinçle yükselerek açılış
Low tight close-up with telephoto compression	Telefoto sıkıştırmalı alçak sıkı yakın plan
Close, wide and low for exaggerated depth	Abartılı derinlik için yakın, geniş ve alçak
Wide symmetrical + slow push	Geniş simetrik + yavaş yaklaşma
Low hero angle + explosion shake at the current frame	Alçak kahraman açısı + mevcut karede patlama sarsıntısı
Tracking + handheld running shake	Takip + elde koşu sarsıntısı
Subject centred	Konu ortada
Subject on a thirds intersection with leading room	İlerleme paylı, üçler kesişiminde konu
Subject on the phi grid (0.382 / 0.618)	Phi ızgarasında konu (0.382 / 0.618)
Subject at the eye of the golden spiral	Altın spiralin gözünde konu
Subject along the frame diagonal	Kare köşegeni boyunca konu
Face sharp, background melts	Yüz net, arka plan erir
Sharp subject, clearly soft background	Net konu, belirgin yumuşak arka plan
Shallow focus with oval bokeh	Oval bokehli sığ odak
Thin focal slice on the detail	Detayda ince odak dilimi
Everything sharp (f/11)	Her şey net (f/11)
Smallest f-stop that keeps the full subject sharp	Konunun tamamını net tutan en küçük f-stop
Use the f-stop and bokeh values below	Aşağıdaki f-stop ve bokeh değerlerini kullan
Focus on a chosen object	Seçilen nesneye odaklan
Focus on the rig's aim point (follows movement)	Rig'in nişan noktasına odaklan (hareketi izler)
Fixed focus distance	Sabit odak mesafesi
Keep the camera distance, compute the focal length	Kamera mesafesini koru, odak uzaklığını hesapla
Keep the focal length, compute the camera distance	Odak uzaklığını koru, kamera mesafesini hesapla
Use evaluated vertices for tight framing	Sıkı çerçeve için hesaplanmış köşeleri kullan
Use oriented bounding boxes (fastest)	Yönlü sınır kutularını kullan (en hızlı)
Use the object's local -Y axis (Blender front convention)	Nesnenin yerel -Y eksenini kullan (Blender ön kuralı)
Ignore object rotation; front = world -Y	Nesne dönüşünü yok say; ön = dünya -Y
Object faces its local +X	Nesne yerel +X'e bakar
Object faces its local +Y	Nesne yerel +Y'ye bakar
Object faces its local -X	Nesne yerel -X'e bakar
Object faces its local -Y	Nesne yerel -Y'ye bakar
Custom sensor size	Özel sensör boyutu
Standard 36 x 24 mm still photography format	Standart 36 x 24 mm fotoğraf formatı
Traditional Super 35 motion picture gate	Geleneksel Super 35 sinema penceresi
Sensor-size preset inspired by the Alexa LF large format	Alexa LF büyük formatından esinlenen sensör boyutu
Sensor-size preset inspired by the Alexa Mini open gate format	Alexa Mini open gate formatından esinlenen sensör boyutu
Sensor-size preset inspired by the URSA Mini Pro 12K format	URSA Mini Pro 12K formatından esinlenen sensör boyutu
Sensor-size preset inspired by the V-Raptor VistaVision format	V-Raptor VistaVision formatından esinlenen sensör boyutu
Sensor-size preset inspired by the Venice 2 full-frame format	Venice 2 tam kare formatından esinlenen sensör boyutu
No aspect guide	Oran kılavuzu yok
Cinemascope letterbox guide	Cinemascope letterbox kılavuzu
Theatrical flat guide	Sinema flat kılavuzu
HD / UHD broadcast guide	HD / UHD yayın kılavuzu
Vertical short-form crop guide	Dikey kısa video kırpma kılavuzu
Square crop guide	Kare kırpma kılavuzu
Instagram portrait crop guide	Instagram dikey kırpma kılavuzu
Plain resolution presets	Sade çözünürlük ön ayarları
Social / production platform presets	Sosyal medya / prodüksiyon platform ön ayarları
Quick solid-shaded previews	Hızlı düz gölgeli önizlemeler
Effects On	Efektler Açık
Default: 	Varsayılan:
File not saved yet - exports go to 	Dosya henüz kaydedilmedi - dışa aktarımlar şuraya gider:
Stop	Durdur
"""


def _build():
    table = {}
    for line in TR.strip("\n").splitlines():
        if "\t" not in line:
            continue
        en, tr = line.split("\t", 1)
        en, tr = en.replace("\\n", "\n"), tr.replace("\\n", "\n")
        if en and tr and en != tr:
            table[en] = tr
    return table


TABLE = _build()


def translations_dict():
    data = {}
    for en, tr in TABLE.items():
        for ctx in ("*", "Operator", "CinematicCamera"):
            data[(ctx, en)] = tr
    return {"tr_TR": data, "tr": data}


def register():
    try:
        bpy.app.translations.register(__name__, translations_dict())
    except ValueError:  # already registered (reload)
        bpy.app.translations.unregister(__name__)
        bpy.app.translations.register(__name__, translations_dict())


def unregister():
    try:
        bpy.app.translations.unregister(__name__)
    except (ValueError, RuntimeError):
        pass
