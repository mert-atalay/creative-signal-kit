# Sonuç: 1.7.0 sonrası aday

1 Ocak 2027 · dal: `claude/cloud-handoff` · yayınlanmadı, sürüm numarası değişmedi

**Kısaca:** Aday bağımsız incelemeye hazır. Devir notundaki başarısız testler ve incelemenin 16 bulgusu düzeltildi. Hiçbir şey birleştirilmedi, yayınlanmadı, kimseye mesaj gitmedi. Her şey uydurma verilerle denendi.

## Doğrulananlar

- **Bulgular:** Hepsi önce burada tekrarlandı, sonra düzeltildi. Yeni testler eski kodda başarısız oluyor, yeni kodda geçiyor.
- **Ayrı deneme:** Düzeltmeleri yapmayan bir ajan kendi testlerini yazdı ve iki turda yeni eksikler buldu. Biri, benim düzeltmemin getirdiği bir hataydı: “Öğrencilere ilk ders ücretsiz” gibi koşullu hediyeler sorulmadan kabul ediliyordu. Önemli olanlar düzeltildi. Son düzeltmelerden sonra ajan üçüncü kez çalışmadı, ama testleri geçiyor.
- **Temiz kopya:** 4135 Python testi çalıştı, hata yok. 9 test atlandı. Tarayıcı isteyen üçü ayrıca çalıştırıldı ve geçti. Kalan altısı Windows, macOS veya başka tür bir dosya sistemi ya da kullanıcı istiyor.
- **Tarayıcı:** 20 test dosyasının hepsi geçti. Paketlenmiş demo da ayrıca denendi. Dosya seçme adımı bir kez takıldı, çünkü Chrome bazen ilk tuşu görmüyor. Test artık tuşa yeniden basıyor ve art arda üç kez geçti.
- **Diğer kontroller:** `ruff` 0.17.8, `codex_skills.py --check`, `uv lock --check`, gereksinim listeleri, eklenti testleri ve paketleme sorunsuz.
- **Baştan sona deneme:** Uydurma bir bisiklet atölyesiyle reklam yükleme, etiketler, brif, yeni reklam kontrolü, uydurma sonuç ve bu sonuçtan öğrenen ikinci brif. Ekranlara bilgisayar ve telefon genişliğinde baktım, taşma veya hata yok.

## Kullanırken fark edeceklerin

- “Bilmiyorum” artık bir cevap. Kit aynı etiketi tekrar sormuyor.
- Resimdeki bir satır teklifi sınırlıyorsa (“80 dolar üstü”, “üyelere”, “pazara kadar”) kit sana soruyor.
- Şansla açıklanabilecek listelerde bunu ilk cümle söylüyor.
- Yeni bir reklama “Distinct concept” demek zorlaştı. Aynı resim, okunmamış yakın bir reklam veya çelişen iki okuma varsa cevap açık kalıyor.

## Canlı kontrol bekleyenler

- Gerçek Meta hesabı: hem bağlayıcı hem kendi API erişimi
- Gerçek Gemini, kendi sunucundaki model ve Hermes
- Gerçek reklam fotoğrafları ve videoları. Fotoğraf araması uydurma resimlerle ayarlandı.
- Windows ve macOS
- GitHub'daki otomatik kontroller. Bu dalda çalıştırılmadı.

## Engelli olanlar

- Mac'indeki inceleme betikleri, özel notlar ve gerçek reklamlarla deneme burada yok. Bulguları yazılı tariflerinden yeniden kurdum.
- Pillow 13.0.0'da bilinen bir açık var (CVE-2026-137940), düzeltilmiş sürümü henüz çıkmadı. Kit açığın olduğu bölümü kullanmıyor ve proje bunu zaten geçici istisna sayıyor. Yeni sürüm çıkınca istisna kalkmalı.

## Yapılmayanlar

- Birleştirme, sürüm, yayın, pull request.
- Bazı nadir sınırlar hâlâ sorulmuyor, örneğin tek başına “FOR TEACHERS”. Bazı zararsız satırlar da gereksiz soruluyor, örneğin “Open until 6 pm”.
- Birkaç sayfada birden bakılırsa üçten fazla “en yakın reklam” seçilebiliyor.
- Ortak tasarımı paylaşan reklamlar için bir not hâlâ “aynı fotoğraf olabilir” diyebiliyor.

## Senin kararın

Yardımcı bütün resimlerine hiç bakmadıysa, kit yalnızca okunan reklamlara dayanarak “Distinct concept” diyebiliyor ve sıradaki adım olarak o bakışı gösteriyor. Bunu yasaklamak daha güvenli olur, ama eski kabul testleri bu davranışı bilerek istiyor. Değiştirmedim, belgede açıkça yazdım. Önerim: bağımsız incelemede buna ayrıca bakılsın.

## Değişen eski testler

- 1.7.0'dan kalan testlerden yalnızca `test_ask_ads` içindeki bir satır değişti. Devir notu bunu istiyordu.
- Yayınlanmamış adayın birkaç testi yeni kurallara uyarlandı: `test_luck_in_lists`, `test_pair_form`, `test_answer_holds`, `test_silent_picture`. `test_desk` artık kısa bir süre bekliyor, iki tarayıcı testi de tuşa yeniden basıyor.
- Ajanın bir testini, yukarıdaki karar yüzünden belgedeki davranışa göre değiştirdim: `test_nobody_looked_at_all`.

Yayından önce bu dosya ile `HANDOFF.md` silinmeli.
