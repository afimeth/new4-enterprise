# New4 Enterprise (Türkçe özet)

Bu sayfa [README.md](README.md) dosyasının kısa Türkçe özetidir. Olgular aynıdır; ayrıntı ve
kanıt dizini İngilizce dosyalardadır.

New4, yapay zekâ ajanlarını (Claude, ChatGPT, Gemini, yerel modeller) gerçek makinelerde açık
sınırlar altında çalıştırmak için sağlayıcıdan bağımsız bir ortamdır: kapsamı sınırlı kimlik
bilgileri, her değişiklikte bir işlem kimliği ve her eylem için hash zincirli bir makbuz.

Bu depo, bir şirketin New4 operatöründen bugün alabileceği kapsamı belli hizmetlerin ve
kurulabilir bileşenlerin kataloğudur. Sunan: 2026-11-30'da Türkiye'de kurulan tek kişilik bir
şirket. GitHub: [afimeth](https://github.com/afimeth). Site: [n4u.tech](https://n4u.tech).

Bu katalog, n4u.tech'te uzun vadeli yol haritasında görünen "New4 Enterprise" ürün kademesi
değildir. Buradaki hiçbir şey yayınlanmış, kendi kendine kurulan bir ürün değildir. Her kalem,
operatörün yürüttüğü bir pilottur.

## İki dakikada

- **Ne alınabilir:** aşağıdaki dokuz pilottan biri. Her birinin teslim listesi ve teslimde sizin
  çalıştıracağınız kontroller vardır.
- **Nasıl doğrulanır:** her olgu bir etiket (VERIFIED, DEMOED, IMPLEMENTED) ve bir kaynak taşır.
  Dizin: [EVIDENCE.md](EVIDENCE.md). Özel kaynaklar istek üzerine salt okunur açılır.
- **Sınırlar:** tek operatör, ev laboratuvarı ölçeği, üçüncü taraf kullanıcılı üretim ortamı yok,
  bağımsız güvenlik incelemesi yok, sertifika yok, SLA yok.
- **Süreç:** keşif, kapsamı belli pilot, yazılı kabul ölçütleri, teslim. Bkz.
  [ENGAGEMENT.md](ENGAGEMENT.md). Fiyat kapsama göre verilir; burada fiyat yoktur.

## Katalog

| # | Hizmet | Ne alırsınız | En güçlü kanıt |
|---|--------|--------------|----------------|
| 1 | [Makbuzlu ajan kontrol düzlemi](offerings/agent-control-plane.md) | Ajan eylemlerinin geçtiği makine başına bir geçit: kapsamlı kimlik bilgileri, işlem kimlikleri, hash zincirli makbuzlar, sağlık kontrolü | Ürün deposunda 266/266 Node testi (2026-12-02'de yeniden çalıştırıldı); canlı bir düğümün makbuz zinciri 2026-12-02'de yeniden kontrol edildi: 5.182 satır, 0 kırık bağ (VERIFIED) |
| 2 | [OAuth'lu uzak MCP geçidi](offerings/remote-mcp-gateway.md) | Barındırılan bir asistanın araçlarınıza OAuth 2.1 + PKCE, araç izin listesi ve imzalı çağrılarla ulaştığı bir Cloudflare Worker MCP uç noktası | Jeton, izin listesi ve imza retleri kurulumda kaydedildi (DEMOED). Claude.ai ile gösterildi; Gemini akışı doğrulanmadı |
| 3 | [Ajan iş akışları için güvenilir iş ve işlem arka uçları](offerings/reliable-agent-backends.md) | Tekrara ve çökmeye dayanıklı iş veya transfer yolları: idempotency anahtarları, outbox, belirsizlikte HOLD, DAG doğrulama | Dört açık laboratuvar: 16, 17, 10 ve 15 test geçiyor (VERIFIED, 2026-12-02'de yeniden çalıştırıldı) |
| 4 | [Ajan iş akışı incelemesi ve sağlamlaştırma](offerings/review-and-hardening.md) | Mevcut bir ajan iş akışının veya uygulamanın kanıt etiketli incelemesi, ardından testli düzeltmeler | Çıkış politikası (31 test), sha256 inceleme kapsamlı kabul kapısı (58 test), alıntı doğrulayıcı (21 test) (VERIFIED, 2026-12-02'de yeniden çalıştırıldı) |
| 5 | [Karma cihazlarda ajan erişimi pilotu (Linux, Android, iOS)](offerings/device-reach-pilot.md) | Her cihaz yeteneği için bir işlem çalıştırıp makbuz yazan tek bir yoklama; yeniden başlatma sonrası toparlanma ölçümü | Başlangıçta 11/11 yetenek; soğuk yeniden başlatmadan sonra 7/11; bir servis düzeltmesi ve bir elle USB adımından sonra 11/11 (VERIFIED; açık makbuzları yoklamanın kendisi yazar) |
| 6 | [Alan uzmanıyla prototip sprinti](offerings/domain-expert-prototype.md) | Teknik olmayan alan uzmanınızla birlikte kurulan, CI ve yazılı incelemesi olan çalışan bir demo platform | Giriş korumalı canlı sitesi ve Rust arka ucunda testleri olan havacılık emniyeti demo platformu (DEMOED; havayolu üretiminde değil) |
| 7 | [Yerel model ve erişim (retrieval) değerlendirme düzeneği](offerings/evaluation-harness.md) | Yerel modeller ve retrieval için ölçüm deposu ve kontrollü, tekrarlanabilir kontroller | 43 modelde 2.196 yetenek satırı; retrieval hit@5 22/25, kontrol 1/25; SAT önbellek kıyaslaması 972/972 doğrulandı (VERIFIED, küçük örneklemler) |
| 8 | [Ajan makbuzlarının zincir üstünde çıpalanması (yerel zincir pilotu)](offerings/onchain-receipt-anchoring.md) | Bir makbuz günlüğünün başını EVM zincirine çıpalayan ve bir günlüğü buna karşı kontrol eden küçük bir sözleşme ile komut satırı aracı; bunun neyi kanıtlayıp neyi kanıtlamadığına dair yazılı açıklama | [Lab](labs/receipt-anchor/): Foundry 17/17, Python 24/24, elle seçilmiş 5/5 mutant yakalandı; hepsi özel yerel zincirde (VERIFIED, 2026-12-02 çalıştırması; açık ağ yok) |
| 9 | [IoT cihazlar için komut geçidi (simüle)](offerings/iot-command-gateway.md) | MQTT üzerinde yetenek izin listesi, işlem kimlikleri, süreli çevrimdışı kuyruk ve hash zincirli makbuzları olan bir geçit; simüle cihazlarla sınandı | [Lab](labs/iot-command-gateway/): 26 test geçiyor; 16 iş parçacıklı yük çalışması 3.000 gönderim ok, eyleme geçirme = benzersiz kimlik, 8.418 satırlık zincir doğrulandı (VERIFIED, 2026-12-02; loopback, fiziksel cihaz yok) |

## Bu depodaki laboratuvarlar

Kataloğun yanında çalıştırılabilir iki laboratuvar var; her birinde README, tek komutluk test
çalıştırması ve o çalıştırmanın yazdığı kanıt dosyaları bulunur.

- [labs/receipt-anchor](labs/receipt-anchor/): 8. hizmet. Özel yerel zincirde Foundry ve Python
  testleri. Hiçbir açık ağa bağlanmaz.
- [labs/iot-command-gateway](labs/iot-command-gateway/): 9. hizmet. Simüle cihazlara ve loopback
  üzerinde özel bir broker'a karşı pytest ve yük çalışmaları. Hiçbir fiziksel cihaza bağlanmaz.

İkisi de laboratuvar ölçeğindedir, operatör ve yapay zekâ ajanlarınca yazılıp incelenmiştir;
bağımsız denetim yoktur.

## Kanıt etiketleri

| Etiket | Anlamı |
|--------|--------|
| VERIFIED | Bir test çalıştırması, makbuz veya günlük görüldü ve operatör ya da bir yapay zekâ ajanı tarafından yeniden kontrol edildi. Bağımsız denetim değildir. |
| DEMOED | Kayıtlı bir demoda veya kurulum raporunda çalışırken gösterildi; bu katalog için yeniden çalıştırılmadı. |
| IMPLEMENTED | Kod var ve okundu; bu katalog için çalışırken görülmedi. |

## Dürüst sınırlar

- **Tek operatör.** Keşfi, kurulumu ve teslimi yapay zekâ ajanlarıyla çalışan tek kişi yapar.
  Ekip, nöbet düzeni ve SLA yoktur.
- **Ev laboratuvarı ölçeği.** Canlı sistemlerin hepsi operatörün kendi makinelerinde çalışır.
  Üçüncü taraf kullanıcılı bir üretim ortamı henüz yoktur ve hiçbir müşteri kabul imzalamamıştır.
- **Makbuzlar hash zincirlidir, imzalı değildir.** Zincir içindeki değişiklikler yakalanır. Bir
  düğümün günlüğüne yazma erişimi olan biri o düğümün tüm zincirini yeniden kurabilir.
- **Bağımsız güvenlik incelemesi yok.** İncelemeleri operatör ve yapay zekâ ajanları yaptı.
  Hiçbir sertifika yoktur.
- **Havacılık platformu demo aşamasındadır, havayolu üretiminde değildir.** Verisi sentetiktir.
- **8. ve 9. hizmetler yalnızca laboratuvar düzeyindedir.** Çıpalama laboratuvarı yalnızca özel
  yerel zincirde çalıştı: test ağı yok, ana ağ yok, denetim yok, fon yok. IoT laboratuvarı yalnızca
  loopback üzerindeki simüle cihazlarla çalıştı: fiziksel cihaz yok, radyo yok, cihaz firmware'i
  yok.
- **Gösterilmedi:** kurumsal BT yönetimi, MDM, şirket ölçeğinde filo otomasyonu, model eğitimi
  veya ince ayar, kurumsal SSO, çok kiracılı kimlik, verim (throughput) SLO'ları.
- **Ürün çekirdeği genç.** Özel ürün deposunun ilk commit'i 2026-11-21 tarihlidir. Yeni
  kurulumların varsayılanı olan sıkı kipin henüz canlı bir geçmişi yoktur: kanıtı kod ve temiz
  düğüm kabul çalıştırmasıdır. Canlı makbuz sayıları, deponun güncel commit'inden derlenmemiş daha
  eski bir kurulumdan gelir.

## Özel depolar ve canlı demo

Kanıt depolarının bir kısmı özeldir. Bir değerlendirme kapsamında, istek üzerine, salt okunur
paylaşılır. Geçidin, makbuzların ve MCP yolunun canlı demosu aynı şekilde ayarlanabilir.
İletişim: GitHub ([afimeth](https://github.com/afimeth)) veya [n4u.tech](https://n4u.tech)
üzerindeki iletişim bağlantısı.
