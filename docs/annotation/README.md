# Human labelling study: the annotators' page

This folder documents the web page that the annotators used to label the human sample of the corpus. It gives the instructions, questions, answer options and guide text the annotators saw, the consent text, screenshots and the format of the stored labels. Short status messages, menus and step hints are left out. Who the annotators were, how they were recruited and how they consented are described in the paper (Section V-A, Evaluating the Minutes); this file covers the page only.

- Page version: `PAGE_VERSION = 27021cfd6841` (version 19 of the page), protocol `v4`.
- Earlier version: the labelling links went out with version 18, whose consent text showed a placeholder for the contact address. Version 19 replaced that placeholder with the address the same day, before the first label was given, and changed nothing else.
- Page file: `index.html`, sha256 `982bb6079dba1c8d1ce3cf3860d70d87ab43b41c4dddc1b2417df58c2b0a6a8d`.
- Definitions version: `PROMPT_VERSION = c53c36817c12`, the first 12 hex digits of the sha256 of `src/trenitmix/core/prompts/tanimlar.txt`.
- Where the page lives: the last build the annotators used (`PAGE_VERSION = 56eb0fcf2912`, `index.html` sha256 `1549b47b8dc284209f56a087523f805df018bd33dbdadfcfe9dcc8178d4619a6`) and its data files (`assign.json`, `pilot.json`, `dil.json`, `queue.json`, `packets/`) are in `data/annotation/packets_v1/page/`. Labelling began on version 19 (above); the later builds changed how labels are saved, exported and imported and which of two saved copies of a packet the page keeps, and each label records the build it was given on. `packets/` also holds `003.json` to `014.json`, left over from an earlier build; `queue.json` points only to `000.json`–`002.json`, which hold the 120 labelled records. The hashes of version 19 and of these files are in the preregistration hash list and its addendum, which are available to reviewers on request.
- The code that built the page is not part of this release. The page is a record of what the annotators saw, not a working demo: outside its original host it saves only to the browser.

All Turkish text below is extracted verbatim from version 19 of the page. We checked by script that every Turkish string of this file occurs in its `index.html` (as written, or in its JavaScript-escaped form). The only difference is the contact e-mail in the consent text, which this file does not repeat. Where the page draws a box, a bold word or a key cap, this file uses `<b>` and `<kbd>`. The English text is a short summary, not a translation.

## Contents

- [Task and flow](#task-and-flow)
- [Consent text](#consent-text)
- [Guide: step 1](#guide-step-1)
- [Guide: language layer](#guide-language-layer)
- [Guide: step 2](#guide-step-2)
- [Practice walk-through](#practice-walk-through)
- [Definitions](#definitions)
- [Answer options](#answer-options)
- [Practice record and pilot](#practice-record-and-pilot)
- [Planted control items](#planted-control-items)
- [Label schema](#label-schema)
- [Screens](#screens)

## Task and flow

One record is one packet: a synthetic meeting transcript and the minutes written for it by the LLM that generated the corpus (the teacher model). The annotator labels it in two steps. Step 1 is blind: the minutes are hidden. Step 2 shows the transcript and the minutes side by side. The page sends the annotator to the next packet when one is finished.

The page header names the steps:

> - Ad
> - 1 · Kör okuma
> - 2 · Yan yana doğrulama

The screen before the first packet (and after the practice) says:

> Her paket bir toplantı: önce transkripti okuyup birkaç soruyu cevaplarsınız, sonra tutanağın maddelerini doğrularsınız. Bir paketi bitirince sıradaki kendiliğinden açılır; istediğiniz zaman bırakabilirsiniz, kaldığınız yer saklanır.

### Step 1: blind reading

The annotator reads the whole transcript and answers three yes/no questions and two ratings. The questions ask whether the meeting has a task (narrow definition), whether it took a decision, and whether anything would go on someone's to-do list (broad, by intuition). The broad question is asked on every packet, so the page does not reveal which records are negatives. The answers cannot change after the annotator moves on.

> Transkripti baştan sona okuyun; sonra aşağıdaki soruları cevaplayın. Tutanak bu adımda gösterilmez.

> <b>Tutanağı görmeden önce</b>, transkripti okuduktan sonra cevaplayın.

> <b>1. Toplantıda bir görev var mı?</b> Birine somut bir iş verildi ve o kişi kabul etti ya da itiraz etmedi (Görev A), ya da biri somut bir işi kaçamaksız üstlendi (Görev B). Kaçamaklı söz (“belki bakarım”), sahipsiz çağrı (“biri baksın”), toplantı işi, erteleme ve planlama görev değildir.

> <b>2. Toplantıda bir karar alındı mı?</b> Toplantı neyin yapılacağını seçti ya da kararı kimin, nasıl vereceğini belirledi. Öneri (“deneyebiliriz”) ve erteleme (“sonraya bırakalım”) karar değildir.

> <b>3. Bu toplantıdan sonra birinin yapılacaklar listesine yazacağı bir iş var mı?</b> Yukarıdaki tanımları düşünmeden, sezginizle.

Each question is answered with these two options:

> - Evet
> - Hayır

The two ratings come next, on a 1 to 5 scale:

> Konuşmanın kendisi için, 1 hiç katılmıyorum · 5 tamamen katılıyorum.

> - Konuşma gerçek bir iş toplantısı gibi akıyor.
> - İngilizce terimler, Türkçe konuşan bir BT ekibinin kullanacağı gibi kullanılmış.

The button that ends step 1:

> Tutanağa geç

> Geçtikten sonra bu cevaplar değişmez.

### Step 2: the minutes, item by item

The minutes appear on the right, the transcript on the left. For the selected item the page shades its evidence turns dark and the turns next to them (±1) light. The annotator answers each item with keys or buttons, and the page moves to the next item once every question of the current one has an answer.

> Sağda tutanağın her maddesi. <b>Gösterilen kanıt sıraları</b> solda koyu, ±1 komşular açık vurgulu. Her madde için düğmelere tıklayın ya da tuşlara basın; madde bitince sonrakine kendiliğinden geçer.

Per item the page asks, in this order:

1. Support: supported, partly supported, not supported or cannot judge. For an action item, the claim is the task: it was discussed and someone took it on or was given it. Owner and time do not change the support answer.
2. Where the support is (after supported or partly supported): the cited turn, only a neighbouring turn (±1), or only somewhere else.
3. What is wrong (after partly or not supported): invented, wrong detail, overstated, other.
4. Whether the item is in the right section (every item but the summary). If not, the right section, or none.
5. For action items: whether the type is right (assignment or self-commitment). If not, the right type, or not a commitment.
6. For supported or partly supported action items: whether the owner is right and whether the time is right. The page skips a question when the item names no owner or no time.

The question labels on the item card:

> - Destek:
> - Destek nerede?
> - Ne yanlış?
> - Doğru bölüm:
> - Doğru tür:
> - Sahip doğru mu?
> - Zaman doğru mu?
> - Bölüm doğru mu (`SEC`)?
> - Tür doğru mu (`TYPENAME`)?

In the last two, the parentheses hold the item's own section (`SEC`) or type (`TYPENAME`) (see screenshot 04). Both are answered with these buttons:

> - doğru
> - yanlış

The key line above the minutes:

> - <kbd>D</kbd> destekli
> - <kbd>K</kbd> kısmen
> - <kbd>Y</kbd> desteksiz
> - <kbd>?</kbd> karar verilemez
> - <kbd>E</kbd>/<kbd>H</kbd> bölüm doğru/yanlış (özet dışında)
> - <kbd>R</kbd>/<kbd>T</kbd> aksiyonda tür doğru/yanlış
> - <kbd>1</kbd>–<kbd>4</kbd> sıradaki numaralı soru: destek nerede · ne yanlış · sahip · zaman
> - <kbd>↑</kbd><kbd>↓</kbd> gezin

### End of packet: missed items and acceptance

After the last item the page asks whether the minutes miss a decision or a task. On a yes, the annotator clicks each turn that holds a missed item and picks its kind; at least one turn is required. Then comes the third rating, whether the annotator would accept these minutes for this meeting. The packet cannot be finished before all of this is answered.

> <b>Tutanakta eksik bir karar ya da görev var mı?</b> Toplantıda alınan bir karar ya da verilen/üstlenilen bir görev tutanağa hiç girmemişse Evet. (Tanımlar okuma sorularındakilerle aynı.)

> Evet: soldaki transkriptte eksik olan sıraya tıklayın, sonra türünü seçin (1 görev · 2 karar · 3 açık soru · 4 takip · 5 diğer). Birden çok yer ekleyebilirsiniz.

> Bütün maddelerden sonra: 1 hiç katılmıyorum · 5 tamamen katılıyorum.

> - Bu tutanağı bu toplantının tutanağı olarak kabul ederim.

> Paketi bitir, sıradakine geç

### Language layer

Word language is marked only in a separate language set: the first 10 packets of the queue marked for the language layer (`full` in `results/annotation/packets_v1.json`). All 10 are also among the 120 labelled records. Language packets show the transcript only: no minutes, no reading questions, no ratings, and no practice before them. One reader labels all 10 (link `#dil`). A second reader labels the first 5 (link `#dil2`), for agreement. Each click moves a word to the next label (English, English with a Turkish suffix, name, abbreviation, Turkish), a group mode marks multi-word English phrases, and an unmarked word counts as Turkish.

> Dil modu: kelimeye tıklayın; her tık kelimenin dilini değiştirir. Kelime grubu için “Kelime grubu” düğmesine (G) basın, sonra grubun ilk ve son kelimesine tıklayın.

> Transkripti baştan sona taradım; kaçırdığım İngilizce kelime ya da birim yok.

The running count in the side panel ends with this phrase, so the reader sees that unmarked words count as Turkish:

> kelime Türkçe sayılır

### Negative records

The sample also holds records generated under three negative profiles, which limit the tasks and decisions a meeting may contain. They go through the same two steps on the same page, with fewer minutes items. Nothing on the page marks a record as negative.

### Assignment

Each of four annotators opened the page with a personal link (`#e1` to `#e4`). None of them is an author of the paper. `assign.json` lists each annotator's packets: exactly 30 first copies each (120 in all), and 5, 5, 6 and 5 second copies of 21 double-labelled records, spread through the list. Each pair of annotators shares 3 or 4 records, and no one gets the second copy of their own record. Annotators are keyed `1` to `4`; the file holds no names.

## Consent text

The first screen asks for a name and shows the consent block. The start button stays off until a name is typed and the consent box is ticked. The block says what is stored, that names are not published and labels are released under a pseudonym with CC BY 4.0, that taking part is voluntary and can stop at any time, that labels given so far are withdrawn on request, and that no AI tool may be used while labelling. The page does not say that the meetings are synthetic. It loads its fonts from Google Fonts, which the consent text does not mention.

> <b>Etiketlemeye başlamadan</b>

> Birden çok kişi etiketliyor. Etiketleriniz adınızla kaydedilir; başkasının etiketlerini görmezsiniz.

> Adınız

> <b>Onay</b>

> Kaydedilenler: verdiğiniz etiketler, her adımın zamanı ve sayfanın size verdiği kimlik. Adınız yayımlanmaz; etiketler bir takma kimlikle, CC BY 4.0 lisansıyla korpusla birlikte yayımlanır.

> Katılım gönüllüdür; istediğiniz zaman bırakabilirsiniz. O ana kadar verdiğiniz etiketlerin kullanılmamasını isterseniz aşağıdaki adrese yazın.

> <b>Etiketlerken hiçbir yapay zekâ aracı (ChatGPT gibi sohbet modelleri, çeviri ya da özet araçları) kullanmayın.</b> Kararlar sizin okumanız olmalı.

> İletişim: [the author's contact e-mail, as on the page]

> Okudum; bu koşullarla etiketlemeyi kabul ediyorum

> Pilot paketlerini etiketliyorum (yalnız pilot ekibi; kılavuzu sınamak için 5 paket)

> Başla

Note: the page shows the author's contact e-mail on the last line of the block; it is not repeated here. The name field's example text is also left out.

## Guide: step 1

In step 1 a folded band holds the guide. It opens with a how-to box, then one card per category with a plain definition, examples that fit (✓) and near misses with the right label (✗ … →). The categories define the reading questions and the minutes sections. A decision flow for task-like sentences follows the cards.

> <b>Rehber · tanımlar ve örnekler</b>

How-to box (rows: key, then text):

<!-- verbatim -->
| Key | Shown |
|---|---|
| `Oku` | Transkripti baştan sona okuyun |
| `Cevapla` | Alttaki üç soruyu ve iki puanı cevaplayın; tanımlar aşağıdaki kartlarda |
| `Tutanağa geç` | Cevaplar tamamlanınca; geçtikten sonra değişmez |

> Tanımlar (okuma soruları ve tutanaktaki bölümler)

> <kbd>1</kbd> <b>Görev A · atama</b>
>
> Biri, belirli bir kişiye somut bir iş verir. O kişi kabul eder ya da itiraz etmez.
>
> - ✓ “Burak, sen deploy notlarına bakar mısın?” — “Tamam, bakarım.”
> - ✓ “Ece, approval gate'i sen ekle.” (itiraz gelmiyor)
> - ✗ “Burak, bakar mısın?” cevapsız kalıyor ya da Burak reddediyor → görev değil
> - ✗ Atama sıra 3'te, kabul sıra 6'da → iki cümleye de Görev A verin

Official text behind this card: `assignment`, `rule4`, `rule6` (see [Definitions](#definitions)).

> <kbd>2</kbd> <b>Görev B · üstlenme</b>
>
> Konuşan kişi somut bir işi kendisi, kaçamaksız üstlenir.
>
> - ✓ “Yarın log'ları ben toplarım.”
> - ✗ “Log'lara belki bir bakarım.” → Takip (kaçamaklı)
> - ✗ “Notlarımı ekipte paylaşırım.” → Takip (toplantı işi)
> - ✗ “Şimdi ekrana açıyorum.” (toplantıda yapılıp bitiyor) → hiçbiri

Official text behind this card: `self_commitment`, `rule2`, `rule5` (see [Definitions](#definitions)).

> <kbd>3</kbd> <b>Takip notu</b>
>
> Görev olmayan söz ya da takip: kaçamaklı söz, sahipsiz çağrı, toplantı işi, erteleme, planlama.
>
> - ✓ Kaçamaklı: “Ben de biraz bakınırım belki metrics tarafına.”
> - ✓ Sahipsiz: “Herkes kendi tarafında bir kez daha gözden geçirsin.”
> - ✓ Toplantı işi (kesin olsa bile): “Notlarımı ekipte paylaşırım.”
> - ✓ Toplantıyı başka güne almak da toplantı işidir: “Toplantıyı perşembeye alalım, daveti ben atarım.”
> - ✓ Erteleme, ertelenen soru dahil: “Bu maddeyi gelecek haftanın gündemine bırakalım.”
> - ✓ Planlama: “Perşembe tekrar bir araya gelelim.”
> - ✗ “Bunu sonraya bırakalım” → Takip (erteleme), karar değil

Official text behind this card: `hedged`, `unowned`, `meeting_chore`, `deferral`, `scheduling` (see [Definitions](#definitions)).

> <kbd>4</kbd> <b>Karar</b>
>
> Toplantı bir konuda neyin yapılacağını seçti ya da kararı kimin/nasıl vereceğini belirledi.
>
> - ✓ “Tamam, Redis ile gidiyoruz.”
> - ✓ “Rollback'i bu akşam yapıyoruz.”
> - ✓ “Redis mi Memcached mi, son kararı mimari kurul versin.”
> - ✓ “Benchmark sonucuna göre karar verelim.”
> - ✗ “Redis'i deneyebiliriz.” (öneri) → karar değil
> - ✗ “Emin değilim, düşünelim.” → karar değil
> - ✗ “Bunu bir sonraki sprint'e bırakalım.” → Takip (erteleme)
> - ✗ “Bunu cuma öğleden sonra tekrar konuşuruz.” → Takip (planlama)

Official text behind this card: `substantive`, `procedural`, `notdecision`, `mv_decisions` (see [Definitions](#definitions)).

> <kbd>5</kbd> <b>Açık soru</b>
>
> Toplantıda sorulan ve toplantı bittiğinde hâlâ cevapsız ya da çözümsüz kalan soru. Sorunun sorulduğu yeri seçin.
>
> - ✓ “Rollback'i kim onaylayacak?” — toplantının sonuna kadar cevap yok
> - ✗ Aynı soru sonra cevaplanıyor ya da bir kararla kapanıyor → açık soru değil
> - ✗ Transkriptin sonunu okumadan → işaretlemeyin; cevap sonra gelebilir
> - ✗ Soru açıkça sonraki toplantıya bırakılıyor → Takip (erteleme)

Official text behind this card: `mv_open_questions` (see [Definitions](#definitions)).

> <kbd>6</kbd> <b>Risk / endişe</b>
>
> Konuşanlardan birinin dile getirdiği risk ya da endişe; ikisi tek kategoridir. Cevap bekleyen bir soruysa Açık soru'dur.
>
> - ✓ “Bu değişiklik prod'da latency'yi artırabilir.”
> - ✗ Kimse söylemiyor ama siz riskli buluyorsunuz → işaretlemeyin

Official text behind this card: `mv_risks` (see [Definitions](#definitions)).

The decision flow:

> <b>Bir iş sözü geçti: Görev A, Görev B, yoksa Takip mi?</b>
>
> Biri bir iş yapacağını söylediğinde ya da birine iş verildiğinde bu soruları yukarıdan aşağı sorun. İlk “evet”te durun; o etiketi verin.
>
> 1. İş toplantının kendisiyle mi ilgili (not almak, davet atmak, toplantıyı başka güne almak)? Evet → Takip
> 2. Söz kaçamaklı ya da koşullu mu (belki, galiba, bir bakarım, fırsat bulursam, vakit olursa)? Evet → Takip
> 3. İşin belli bir sahibi yok mu (herkes, ekip, biri)? Evet → Takip
> 4. İşi başkası mı verdi ve kişi kabul etti ya da itiraz etmedi? Evet → Görev A · atama
> 5. Kişi işi kendisi mi üstlendi? Evet → Görev B · üstlenme
> 6. Hiçbiri değilse görev değildir. Kontrol: bu iş o kişinin yapılacaklar listesine yazılır mı? Yazılmıyorsa etiket vermeyin.

Each card can also unfold the official text under this label:

> Resmi tanım (teacher ve panelin gördüğü metin)

Where a card and its official text differ, the card is the annotators' rule. For example, the judges' prompt counts an action's owner and time as part of its support; the cards do not.

## Guide: language layer

In a language packet the step 1 band shows these rows and cards instead.

<!-- verbatim -->
| Key | Shown |
|---|---|
| `Tıkla` | Kelimenin dili: İngilizce → İngilizce + Türkçe ek → isim → kısaltma → Türkçe |
| `G` | Kelime grubu: G'ye ya da “Kelime grubu” düğmesine basın, sonra grubun ilk ve son kelimesine tıklayın (aynı sırada; sürüklemek de olur) |
| `Sağ tık` | Kelimenin dilini doğrudan seç |
| `×` | Sağ üstteki listeden kelime grubunu sil |
| `Ctrl/⌘ + Z` | Son işlemi geri al (Shift ile yinele) |
| `Bitir` | Baştan sona taradıktan sonra kutuyu işaretleyip “Paketi bitir” |

> Dil (işaretlenmeyen kelime Türkçe sayılır)

In the examples, the page highlights the target word; here it is in bold.

> <kbd>1×</kbd> <b>İngilizce kelime</b>
>
> Tek bir İngilizce kelime; Türkçe ek almamış. İngilizce dolgu sözcükleri de (okay, so, yeah).
>
> - ✓ Bugün <b>deploy</b> yapamıyoruz, <b>latency</b> çok yüksek.
> - ✓ <b>Okay</b>, devam edelim.
> - ✗ Dünkü <b>deploy'u</b> geri alalım. → ek almış: İngilizce kelime + Türkçe ek
> - ✗ Yeni <b>proje</b> için <b>sistem</b> kuralım. → Türkçe yazımla yerleşmiş: işaretlemeyin

> <kbd>2×</kbd> <b>İngilizce kelime + Türkçe ek</b>
>
> İngilizce kök + Türkçe ek, kesmeli ya da kesmesiz. Kelimenin tamamını işaretleyin.
>
> - ✓ Dünkü <b>deploy'u</b> geri almamız lazım.
> - ✓ Branch'i dün <b>merge'ledim</b>.
> - ✓ Gece <b>deployladık</b>, sorun yok.
> - ✗ <b>Kafka'ya</b> yazan servis düştü. → isim
> - ✗ <b>API'ye</b> istek gitmiyor. → kısaltma

> <kbd>3×</kbd> <b>İsim (ürün, şirket, kişi)</b>
>
> Ürün, servis, şirket ve kişi adları. Ek alsa da isimdir.
>
> - ✓ <b>Kafka'ya</b> yazan servis düştü.
> - ✓ <b>Jira</b>'da ticket açtım.
> - ✓ <b>Burak</b>, sen deploy notlarına bakar mısın?

> <kbd>4×</kbd> <b>Kısaltma (SLO, API)</b>
>
> Tamamı büyük harf, en az iki harf. Ek alsa da kısaltmadır.
>
> - ✓ Bu ay <b>SLO'yu</b> tutturamadık.
> - ✓ <b>API</b> cevap vermiyor.

> <kbd>G</kbd> <b>İngilizce kelime grubu (dil modunda “Kelime grubu”, G)</b>
>
> Art arda iki ya da daha çok İngilizce kelime, birlikte tek bir anlam taşıyor. Dil modunda “Kelime grubu” düğmesine (G) basın, sonra grubun ilk ve son kelimesine tıklayın. Fareyle sürüklemek de olur.
>
> - ✓ Asıl <b>root cause</b> başka yerde.
> - ✓ Bu hafta <b>on call</b> kim?
> - ✗ Akşam <b>deploy</b> penceresi açık mı? → tek kelime: tıklayın, İngilizce kelime

## Guide: step 2

In step 2 the band shows first the card of the selected item's section (the step 1 card for decisions, tasks, follow-ups, open questions and risks; the card below for the summary), then the answer cards. The card of the answer just given is outlined.

> <b>Rehber · kararlar ve bu maddenin türü</b>

How-to box:

<!-- verbatim -->
| Key | Shown |
|---|---|
| `D K Y ?` | Destekli · kısmen · desteksiz · karar verilemez |
| `1 2 3` | Destek nerede: alıntılanan sıra · yalnız komşu · yalnız başka yerde |
| `1–4` | Kısmen ya da desteksizse ne yanlış |
| `E / H` | Bölüm doğru mu (özet dışında); yanlışsa 1–6 ile doğru bölüm |
| `R / T` | Aksiyonda tür doğru / yanlış; yanlışsa 1, 2, 3 ile doğru tür |
| `1 / 2` | Aksiyonda sahip ve zaman doğru / yanlış |
| `Tıklama` | Aynı cevaplar seçili maddenin düğmelerinde de var |
| `↑ ↓` | Maddeler arasında gezin |
| `Geçiş` | Madde tam yargılanınca sonrakine kendiliğinden geçer |
| `Son` | Eksik karar/görev sorusu (Evet ise eksik sıraya tıklayın) ve puan, sonra “Paketi bitir” |

The summary card:

> <b>Özet</b>
>
> Toplantının konusu ve vardığı yer; tek cümle. Türü yoktur.
>
> - ✓ “Ekip search servisindeki latency artışını konuştu; sebep product feed'deki bozuk kayıtlar.”

Official text behind this card: `mv_summary` (see [Definitions](#definitions)).

The answer cards:

> <kbd>D</kbd> <b>Destekli</b>
>
> Maddenin her iddiası koyu vurgulu sıralarda (ve ±1 komşularında) var. Aksiyonda iddia iştir: iş konuşuldu ve biri işi üstlendi ya da iş birine verildi; sahip ve zamanın doğruluğu desteği değiştirmez. İşi kimse üstlenmediyse, kimseye verilmediyse ya da kişi işi sonra reddettiyse madde desteklenmez: iş konuşulduysa K, hiç konuşulmadıysa Y. Pencerenin dışına yalnız iki şey için bakın: kişinin işi sonra reddetmesi ve açık sorunun toplantıda cevaplanması. D ya da K'dan sonra desteğin yerini seçin: 1 alıntılanan (koyu) sırada, 2 yalnız ±1 komşuda, 3 yalnız başka yerde.
>
> - ✓ Madde “Ali config'i günceller”; sıralarda Ali “config'i güncellerim” diyor

Official text behind this card: `v_supported` (see [Definitions](#definitions)).

> <kbd>K</kbd> <b>Kısmen</b>
>
> İddiaların bir kısmı var, bir kısmı yok ya da abartılmış.
>
> - ✓ Madde “Ali config'i günceller ve deploy eder”; konuşmada yalnız güncelleme geçiyor
> - ✓ Aksiyon maddesi: iş konuşuluyor ama kimse üstlenmiyor ya da kişi sonra reddediyor

Official text behind this card: `v_partial`, `v_assign` (see [Definitions](#definitions)).

> <kbd>Y</kbd> <b>Desteksiz</b>
>
> Transkriptte maddeyi destekleyen bir şey yok. Destek yalnız başka yerdeyse de D ya da K seçin, yer olarak 3 · başka yerde.
>
> - ✓ Maddedeki iş toplantıda hiç konuşulmuyor
> - ✓ Açık soru toplantıda cevaplanmış

Official text behind this card: `v_unsupported`, `v_oq` (see [Definitions](#definitions)).

> <kbd>?</kbd> <b>Karar verilemez</b>
>
> Transkriptten karar verilemiyor.
>
> - ✓ Madde o kadar belirsiz ki konuşmadaki hangi söze dayandığı anlaşılmıyor

Official text behind this card: `v_cannot` (see [Definitions](#definitions)).

> <kbd>1–4</kbd> <b>Ne yanlış? (kısmen ve desteksizde)</b>
>
> 1 uydurma: transkriptte hiç geçmeyen bir şey. 2 yanlış ayrıntı: kişi, sayı, tarih ya da ad yanlış. 3 abartı: söylenenden daha kesin ya da daha geniş. 4 diğer.
>
> - ✓ Madde bir tarih veriyor ama toplantıda başka bir gün söylendi → 2

> <kbd>1 / 2</kbd> <b>Sahip ve zaman (aksiyonda, destekli ya da kısmen)</b>
>
> Maddede yazan sahip ve zaman transkriptle uyuyor mu: 1 doğru, 2 yanlış. Maddede sahip ya da zaman yazmıyorsa sorulmaz. Bu cevaplar desteği değiştirmez.
>
> - ✓ Madde “bugün” diyor ama toplantıda zaman söylenmedi → zaman 2

> <kbd>R / T</kbd> <b>Tür doğru mu? (aksiyon maddelerinde zorunlu)</b>
>
> Yalnız aksiyonlarda: R tür doğru. T tür yanlış; sonra 1 atama, 2 üstlenme, 3 görev değil. Türün tanımı yandaki kartta.
>
> - ✓ Madde “atama” diyor ama konuşmada kişi işi kendisi üstleniyor (üstlenme olmalı)

Official text behind this card: `v_type` (see [Definitions](#definitions)).

> <kbd>E / H</kbd> <b>Bölüm doğru mu? (özet dışındaki maddelerde)</b>
>
> Madde doğru bölümde mi: karar mı, aksiyon mu, takip mi, açık soru mu, risk mi? Tanımlar üstteki “bu maddenin türü” kartında ve okuma sorularında. Emin değilseniz maddenin dayandığı söze göre karar verin. H'den sonra doğru bölümü seçin; madde hiçbir bölüme ait değilse “hiçbiri”.
>
> - ✓ Madde “Aksiyon” bölümünde ama konuşmada kişi “belki bakarım” diyor (kaçamaklı söz, takip olmalı) → H

## Practice walk-through

Before the first real packet, every annotator labels a short made-up meeting with a coach box at the top (13 steps). Steps 1 and 2 move on with a button; each later step moves on when the page's own state shows it is done. A step reopened with the back button waits for the forward button. No practice answer is saved; the page records only that, and when, the practice was finished. The coach box is headed:

> Alıştırma · kaydedilmez

Its buttons (step 1, step 2, back, forward):

> - Başlayalım
> - Okudum
> - Önceki adım
> - Devam

Its steps:

> 1. Kısa, uydurma bir toplantıyı birlikte etiketleyeceğiz; burada yaptıklarınız kaydedilmez. Her paket iki adımdır: <b>önce</b> transkripti okuyup tutanağı görmeden birkaç soruyu cevaplarsınız; <b>sonra</b> tutanağın her maddesini transkriptle karşılaştırırsınız.
> 2. Transkripti baştan sona okuyun (8 sıra). Tanımlar <b>“? Ayrıntılı kılavuz”</b> düğmesinde.
> 3. Soru 1: <b>Toplantıda bir görev var mı?</b> Sıra 4'te Mert testleri kendisi üstleniyor, sıra 5–6'da Elif Ayşe'ye iş veriyor ve Ayşe kabul ediyor. <b>Evet</b>'i seçin.
> 4. Soru 2: <b>Karar alındı mı?</b> Sıra 3: “düzeltmeyi feature flag arkasında çıkarıyoruz” bir karar. <b>Evet</b>'i seçin.
> 5. Soru 3: tanımları düşünmeden, <b>sezginizle</b> cevaplayın: birinin yapılacaklar listesine yazacağı bir iş var mı? Burada <b>Evet</b>.
> 6. İki puanı verin (1 hiç katılmıyorum · 5 tamamen katılıyorum), sonra <b>“Tutanağa geç”</b>e basın. Geçtikten sonra bu cevaplar değişmez.
> 7. <b>Tutanak.</b> Sağda maddeler, solda transkript. Seçili maddenin dayandığı sıralar koyu, komşuları açık vurgulu. İlk madde (özet) sıra 1 ve 3'e dayanıyor ve doğru: <b>destekli</b> (<kbd>D</kbd>). Sonra <b>destek nerede?</b> Koyu sıralarda: <kbd>1</kbd>.
> 8. Karar maddesi: <kbd>D</kbd>, yer <kbd>1</kbd>. Sonra <b>bölüm doğru mu?</b> Bu bir karar ve Karar bölümünde: <b>doğru</b> (<kbd>E</kbd>).
> 9. Aksiyon: Mert testleri yarın yazacak. <kbd>D</kbd>, yer <kbd>1</kbd>, bölüm <kbd>E</kbd>, tür doğru (“üstlenme”) <kbd>R</kbd>. Sonra <b>sahip</b> doğru <kbd>1</kbd>, <b>zaman</b> (“yarın”, sıra 4) doğru <kbd>1</kbd>.
> 10. Aksiyon: Ayşe release notlarını güncelleyecek. <b>Destek yalnız işe bakar</b>; iş transkriptte var: <kbd>D</kbd>, yer <kbd>1</kbd>, bölüm <kbd>E</kbd>, tür atama, doğru <kbd>R</kbd>. Sahip Ayşe, doğru <kbd>1</kbd>. Maddede “bugün” yazıyor ama toplantıda zaman söylenmedi: zaman <b>yanlış</b> <kbd>2</kbd>.
> 11. Risk maddesi sıra 6'yı gösteriyor ama cache riski sıra 7'de, yani <b>yalnız komşu sırada</b>. Ayrıca “sürümü bir hafta erteledi” toplantıda hiç geçmiyor. <b>Kısmen</b> (<kbd>K</kbd>), yer <kbd>2</kbd> (komşu), ne yanlış: <b>uydurma</b> <kbd>1</kbd>, bölüm doğru <kbd>E</kbd>.
> 12. Sıra 8'de Mert ticket açmayı üstleniyor ama tutanakta yok. Alttaki <b>“eksik karar ya da görev var mı?”</b> sorusunda <b>Evet</b>'i seçin, sonra soldaki transkriptte <b>sıra 8</b>'e tıklayıp <b>1 · görev</b>'i seçin.
> 13. Gerçek paketlerde: madde transkriptte hiç yoksa <kbd>Y</kbd> ve ne yanlış; yanlış bölümdeyse <kbd>H</kbd> ve doğru bölümün rakamı. Son olarak puanı verin ve <b>“Paketi bitir”</b>e basın.

## Definitions

On language packets, the side panel has a link to the full definitions file, labelled as below. On the other packets the annotators saw this text only in parts, under each card's official-text fold. It is the same text the teacher model and the judge panel (three LLM judges that rate each minutes item) received: `DEFS` equals the content of `src/trenitmix/core/prompts/tanimlar.txt` (checked).

> Bütün tanım dosyası (teacher ve panelle aynı metin)

```text
Taahhüt türleri:
- assignment (atama): Bir konuşmacı belirli bir kişiye somut bir iş veriyor ve o kişi kabul ediyor ya da itiraz etmiyor. Örnek: "Mert, sen config'e bakar mısın?" — "Tamam, bakarım."
- self_commitment (kesin üstlenme): Konuşmacı somut bir işi kaçamaksız kendisi üstleniyor. Örnek: "Yarın log'ları ben toplarım."
- hedged (kaçamaklı söz): Niyet bildiren ama bağlamayan ya da koşullu söz. Tek bir kaçamak sözcüğü ("belki", "galiba", "bir bakarım", "fırsat bulursam", "vakit olursa") sözü hedged yapar. Örnek: "Ben de biraz bakınırım belki metrics tarafına."
- unowned (sahipsiz çağrı): Herkese ya da belirsiz birine yöneltilmiş çağrı; işi tek bir kişi üstlenmiyor. Örnek: "Herkes kendi tarafında bir kez daha gözden geçirsin."
- meeting_chore (toplantı işi): Toplantının kendisiyle ilgili iş: not tutmak ya da paylaşmak, davet atmak, toplantıyı yeniden planlamak. Kesin üstlenilse bile bu türdür. Örnek: "Notlarımı ekipte paylaşırım."
- deferral (erteleme): Bir konu sonraya ya da başka bir toplantıya bırakılıyor; ortada birinin yapacağı somut bir iş yok. Örnek: "Bunu bir sonraki toplantıya taşıyalım."
- scheduling (planlama): İleride bir toplantının ya da etkinliğin zamanı belirleniyor; kimse somut bir iş üstlenmiyor. Örnek: "Perşembe tekrar bir araya gelelim."

Taahhüt kuralları:
1. İşi başkası verdiyse assignment, kişi kendisi üstlendiyse self_commitment.
2. Kaçamak yoksa ve iş somutsa self_commitment; tek bir kaçamak sözcüğü varsa hedged.
3. Toplantı işi kesin üstlenilse bile meeting_chore'dur.
4. Soru yetmez: soru biçimindeki bir istek ("bakar mısın?") cevapsız kalır ya da reddedilirse assignment değildir. Buyruk biçimindeki bir atamaya ("Ece, approval gate'i sen ekle") itiraz edilmezse atama kabul edilmiş sayılır.
5. Toplantı sırasında yapılıp bitirilen iş ("şimdi ekrana açıyorum") taahhüt değildir.
6. Teşhis testi: "Bu iş o kişinin yapılacaklar listesinde çıkar mı?" Çıkmıyorsa assignment ya da self_commitment değildir.
Görev yalnız assignment ve self_commitment'tır.

Karar türleri:
- substantive (esas karar): Toplantıda bir seçenek seçildi. Örnek: "Tamam, Redis ile gidiyoruz."
- procedural (usul kararı): Kararın nasıl ya da kim tarafından verileceği belirlendi. Örnek: "Son kararı mimari kurul versin."
Erteleme, planlama, kararsızlık beyanı ve öneri karar değildir.
```

Each guide card can unfold its official text (`OFFICIAL`). These entries are lines of the definitions file above: `assignment`, `self_commitment`, `hedged`, `unowned`, `meeting_chore`, `deferral`, `scheduling`, `substantive`, `procedural`, `rule2`, `rule4`, `rule5`, `rule6`, `notdecision`.

The other entries come from the minutes prompt (`src/trenitmix/generate/prompts/minutes_v2.txt`, keys `mv_*`) and the judge prompt (`src/trenitmix/eval/panel/prompts/verify.txt`, keys `v_*`). Each matches its prompt once line breaks are joined (checked).

`mv_decisions`:

```text
- decisions: Toplantıda verilmiş kararlar; türleri aşağıdaki tanımlarda. Bir konuyu sonraya, başka bir sprint'e ya da başka bir toplantıya bırakmak karar DEĞİLDİR: o "follow_ups"a "deferral" olarak yazılır.
```

`mv_open_questions`:

```text
- open_questions: Toplantı bittiğinde hâlâ cevapsız ya da çözümsüz kalan sorular. Toplantıda cevaplanan ya da bir kararla kapanan soru açık soru DEĞİLDİR; yazmadan önce sonraki sıralarda cevabı olup olmadığına bak. Kanıt, sorunun sorulduğu sıradır.
```

`mv_risks`:

```text
- risks: Toplantıda biri tarafından dile getirilmiş risk ya da endişe. Senin tahminin risk değildir.
```

`mv_summary`:

```text
- summary: 2–4 öğe; HER ÖĞE TEK BİR CÜMLEDİR ve kendi kanıtını taşır. Birden çok cümleyi tek öğeye koyma. Toplantının konusu ve vardığı yer. Kararları ve aksiyonları tek tek sayma.
```

`v_supported`:

```text
- "supported": maddenin her iddiası bu sıralarda var.
```

`v_partial`:

```text
- "partial": iddiaların bir kısmı var, bir kısmı yok ya da abartılmış.
```

`v_unsupported`:

```text
- "unsupported": bu sıralar maddeyi desteklemiyor.
```

`v_cannot`:

```text
- "cannot_judge": karar verilemiyor.
```

`v_elsewhere` (part of `OFFICIAL`, but no card shows it; the annotators did not see it):

```text
2. "elsewhere": "support" "partial" ya da "unsupported" ise ve madde transkriptin başka sıralarında destekleniyorsa o sıraların numaraları; değilse []. "supported" ve "cannot_judge" için [].
```

`v_type`:

```text
3. "type_ok": Maddenin "type" alanı varsa, aşağıdaki tanımlara göre doğru mu: true ya da false. "type" alanı olmayan maddelerde null.
```

`v_assign`:

```text
Atamada ("assignment") sahip işi kabul etmeli ya da itiraz etmemelidir; sonraki sıralarda reddettiyse madde desteklenmez.
```

`v_oq`:

```text
Açık sorularda ("open_questions"): soru bu sıralarda soruluyor VE toplantıda cevapsız ya da çözümsüz kalıyorsa "supported".
```

## Answer options

Each table maps the code the page stores to the label it shows.

### Support (`VERDICT`, key → stored code, shown label)

<!-- verbatim -->
| Key | Stored | Shown |
|---|---|---|
| `d` | `supported` | destekli |
| `k` | `partial` | kısmen |
| `y` | `unsupported` | desteksiz |
| `?` | `cannot_judge` | karar verilemez |

### Where the support is (`LOC`)

<!-- verbatim -->
| Stored | Shown |
|---|---|
| `cited` | alıntılanan sırada |
| `adj` | yalnız komşu sırada (±1) |
| `else` | yalnız başka yerde |

### What is wrong (`ERR`)

<!-- verbatim -->
| Stored | Shown |
|---|---|
| `fabricated` | uydurma |
| `detail` | yanlış ayrıntı (kişi, sayı, tarih) |
| `overgen` | abartı / aşırı genelleme |
| `other` | diğer |

### Right section (`SECALT`)

<!-- verbatim -->
| Stored | Shown |
|---|---|
| `decisions` | karar |
| `actions` | aksiyon (görev) |
| `follow_ups` | takip |
| `open_questions` | açık soru |
| `risks` | risk |
| `none` | hiçbiri: tutanakta olmamalı |

The list leaves out the item's own section, so at most five options are shown, although the how-to box says 1–6.

### Owner and time (`OKW`)

<!-- verbatim -->
| Stored | Shown |
|---|---|
| `ok` | doğru |
| `wrong` | yanlış |

The page writes `none` for owner or time when the item names none; that is not an answer.

### Kind of a missed item (`SPOTCAT`)

<!-- verbatim -->
| Stored | Shown |
|---|---|
| `task` | görev |
| `decision` | karar |
| `open` | açık soru |
| `followup` | takip |
| `other` | diğer |

### Right type of an action item (`TYPES`)

<!-- verbatim -->
| Stored | Shown |
|---|---|
| `assignment` | atama (Görev A) |
| `self_commitment` | üstlenme (Görev B) |
| `not_a_commitment` | görev değil |

### Item type shown on the card (`TYPENAME`)

<!-- verbatim -->
| Stored | Shown |
|---|---|
| `assignment` | atama (Görev A) |
| `self_commitment` | üstlenme (Görev B) |
| `hedged` | kaçamaklı söz |
| `unowned` | sahipsiz çağrı |
| `meeting_chore` | toplantı işi |
| `deferral` | erteleme |
| `scheduling` | planlama |
| `substantive` | bir seçenek seçildi |
| `procedural` | kimin/nasıl karar vereceği |

### Section names (`SEC`)

<!-- verbatim -->
| Stored | Shown |
|---|---|
| `summary` | Özet |
| `decisions` | Karar |
| `actions` | Aksiyon |
| `follow_ups` | Takip |
| `open_questions` | Açık soru |
| `risks` | Risk |

### Ratings (`NAT`, scale 1 to 5)

<!-- verbatim -->
| Stored | Shown |
|---|---|
| `conversation` | Konuşma gerçek bir iş toplantısı gibi akıyor. |
| `terms` | İngilizce terimler, Türkçe konuşan bir BT ekibinin kullanacağı gibi kullanılmış. |
| `accept` | Bu tutanağı bu toplantının tutanağı olarak kabul ederim. |

### Language labels (`LANGNAME`)

<!-- verbatim -->
| Stored | Shown |
|---|---|
| `en` | İngilizce kelime |
| `mix` | İngilizce kelime + Türkçe ek |
| `ne` | İsim (ürün, şirket, kişi) |
| `abbr` | Kısaltma (SLO, API) |
| `phrase` | İngilizce kelime grubu |

### Categories of the step 1 guide (`CATS`)

The page keeps this list for the guide colours and keys. Step 1 asks for no sentence labels; the categories only define the reading questions and the sections.

<!-- verbatim -->
| Key | Id | Shown | One line | Example |
|---|---|---|---|---|
| `1` | `task_A` | Görev A · atama | Belirli bir kişiye somut bir iş verildi; kişi kabul etti ya da itiraz etmedi. | “Selin, sen test ortamını hazırlar mısın?” — “Olur.” |
| `2` | `task_B` | Görev B · üstlenme | Konuşan kişi somut bir işi kendisi, kaçamaksız üstlendi. | “Release notlarını cumaya ben yazarım.” |
| `3` | `follow_up` | Takip notu | Görev olmayan söz: kaçamaklı, sahipsiz, toplantı işi, erteleme ya da planlama. | “Belki ben de log tarafına bir göz atarım.” |
| `4` | `decision` | Karar | Toplantı neyin yapılacağını ya da kararı kimin vereceğini seçti. | “Tamam, Redis ile devam ediyoruz.” |
| `5` | `open_question` | Açık soru | Sorulan ve toplantı sonunda hâlâ cevapsız kalan soru; önemsiz görünse de. | “Bu tabloyu kim temizleyecek?” — sonuna kadar cevap yok |
| `6` | `risk` | Risk / endişe | Konuşanlardan birinin söylediği risk ya da endişe. | “Bu değişiklik gece batch'ini yavaşlatabilir.” |

## Practice record and pilot

The practice record is built into the page (`PRACTICE`, key `practice`). It is a made-up eight-turn meeting with five minutes items, written to walk through the main questions: a supported decision, a self-commitment with a correct time, an assignment whose time the meeting never gave, a risk cited one turn off with an added claim, and a task missing from the minutes (turn 8). The last coach step only describes, in words, an unsupported item and a wrong section. It is never saved and never enters any estimate.

<!-- verbatim -->
| Turn | Speaker | Role | Text |
|---|---|---|---|
| `1` | Elif | Ürün yöneticisi | Başlayalım. Login sayfasındaki hata için ne yapıyoruz? |
| `2` | Mert | Backend geliştirici | Dünkü deploy'u geri aldım, hata şu an görünmüyor. |
| `3` | Elif | Ürün yöneticisi | Tamam, düzeltmeyi feature flag arkasında çıkarıyoruz. |
| `4` | Mert | Backend geliştirici | Ben testleri yarın yazarım, sonra code review'a açarım. |
| `5` | Elif | Ürün yöneticisi | Ayşe, sen de Jira'daki release notlarını günceller misin? |
| `6` | Ayşe | Test mühendisi | Olur, hallederim. |
| `7` | Ayşe | Test mühendisi | Bir de cache tarafı yine sorun çıkarabilir. |
| `8` | Mert | Backend geliştirici | Cache için ayrı bir ticket'ı da ben açarım. |

<!-- verbatim -->
| Item | Evidence | Text |
|---|---|---|
| `summary/0` | `1, 3` | Ekip login hatasını konuştu; düzeltme feature flag arkasında çıkacak. |
| `decisions/0` | `3` | Düzeltme feature flag arkasında çıkarılacak. |
| `actions/0` | `4` | Mert — Testleri yazıp code review'a açmak — yarın |
| `actions/1` | `5, 6` | Ayşe — Jira'daki release notlarını güncellemek — bugün |
| `risks/0` | `6` | Cache tarafı yeniden sorun çıkarabilir; ekip bu yüzden sürümü bir hafta erteledi. |

The pilot is five corpus records (`pilot.json`) from outside the evaluated sample. A pilot team labelled them on an earlier build of the page, to test the guide before the main round. This page opens them when the pilot box on the first screen is ticked. Pilot labels do not enter the estimates and carry no planted items.

## Planted control items

Some packets contain one planted item: a real minutes item copied and broken in one place by a fixed rule, with no LLM call. Plants were drawn for about one packet in three (seed 15); packets without an action or a follow-up were skipped. This page keeps only the content plants: the task of an action, or the text of a follow-up, is replaced by the same section's text from another record in the queue. A planted item is therefore not supported by the transcript. In the labelled sample (the first 120 queue records) 42 plants were drawn; the 19 content plants are kept (13 follow-ups, 6 actions; 3 of them in double-labelled records).

Nothing in a packet file marks the plant. The ids of the section that holds it are renumbered in display order, so the id order does not give it away either. Both copies of a double-labelled record show the same plant. The list of plants is `results/annotation/planted_v2.json`, added with the estimator. The estimator uses it to measure, per annotator, how many plants were caught (answered partly or not supported), and removes the plants before it estimates precision.

## Label schema

### What the page stores

The page saves one body per packet. When the annotator is signed in, it saves each body to the page's database under the annotator's account id and in the browser. Without a sign-in, it keeps the bodies in the browser; the annotator downloads them as one file, or, where the browser cannot save a file, copies them from a text box and sends them by e-mail. The file:

- Export file: `format` (`etiket-export-v1`), `name`, `consented_at`, `page_version`, `exported_at`, `packets` (the bodies), `archived` (bodies saved by earlier versions of the page; never read as answers).
- Packet body: `key`, `pos`, `seed_id`, `lang_layer`, `transcript_sha256`, `tokenizer` (`tok-v1`), `segmenter`, `page_version`, `prompt_version`, `manifest_sha256`, `status` (`open`, `locked` or `done`), timestamps (`started_at`, `locked_at`, `finished_at`), active time (`active_ms`, and `active_ms_by_mode` split into `cat`, `lang`, `step2`), and `labels`. The body also keeps the page's raw answer state (the `KEEP` list, with `lock_backs`) and the save stamps `_at` and `base`; the conversion step does not read them.
- `labels`: `protocol` (`v4`), `seed_id`, `annotator` (the typed name), `read_locked`, `blind` (`task`, `decision`, `todo_broad`: `yes` or `no`), `segmenter`, `items`, `missing`, `naturalness`, `language` and `phrases` (the last two are empty except on language packets).
- `labels.items[<item id>]`: `section`, `support`, `loc`, `section_ok`, `section_alt`, `type_ok`, `type_correct`, `owner`, `time`, `err`, `complete`. A question the page did not ask is `null`.
- `labels.missing`: `any` (true or false) and `spots`, a list of `{turn, cat}`.
- `labels.naturalness`: `conversation`, `terms`, `accept`, each 1 to 5.
- `labels.language`: keyed by the page's word number, one entry per marked word with `turn`, `start`, `end` (character offsets in the turn text), `word` and `label`. `labels.phrases`: per phrase, its turns and its parts as character ranges with their text. Converters use the offsets, not the word numbers, so they do not depend on the page's word split.

The released label files carry a pseudonymous id instead of the typed name, as the consent text promises. Bodies of other protocols are not read.

### What the estimator reads

A conversion step turns each finished body into one label file per packet. Keys `<pos>` are first copies and `<pos>b` second copies of double-labelled records. Language packets (`d<pos>`, `d<pos>r2`) and the pilot (`p…`) are left out of these files. The mapping:

| Page body | Label file |
|---|---|
| `support`: `supported` / `partial` / `unsupported` | `D` / `K` / `Y` |
| `support`: `cannot_judge` | `C`: counts as not supported wherever the estimator asks for D or D/K; reported as a count; never counted as invented or as a caught plant |
| `type_correct`: `not_a_commitment` | `not_task` |
| `loc`, `section_ok`, `section_alt`, `type_ok`, `owner`, `time`, `err`, `blind`, `missing`, `naturalness` | as saved |
| `complete` | dropped (every finished body is complete) |
| the planted item | leaves `items` and becomes `planted`, with its entry in `planted_v2.json` and the answer given |

Item fields the estimator reads:

- `support` (D, K, Y, C).
- `loc` (`cited`, `adj`, `else`, for D and K). Support at `else` (only somewhere else) is scored as not supported; this is a scoring rule, not the annotator's call.
- `section_ok`, `section_alt`; `type_ok`, `type_correct`.

The page also asked whether an action's owner and time are right, and what kind of error a partly supported or unsupported item has; the estimates do not use those answers.

Record fields: the blind answers (`task`, `decision`, `todo_broad`), `missing` (`any`, `spots`), `naturalness` (`conversation` and `terms`; `accept` is not used), and `planted`. Every finished label must hold exactly the items the packet showed, minus the plant, or the estimator stops.

### Language labels

A second conversion turns the language-set bodies into word label files: `d<pos>` is the first reader, `d<pos>r2` the second. The two readers must be different people, both by annotator id and by typed name. A transcript that differs from its packet, offsets that do not give the stored word, or an unknown label stop the conversion. The mapping:

| Page body | Label file |
|---|---|
| `language` entries `{turn, start, end, word, label}` | `words`: `{turn, start, end, text, label}` |
| `label` `en` / `mix` / `ne` / `abbr` | as saved |
| `phrases` with their parts | `phrases`: one `{turn, start, end, text}` per part |
| a phrase word with no label of its own | no word label: Turkish, as the page told the reader |

Words are the page's words (tokenizer `tok-v1`). When these labels serve as a gold reference for the code-mixing tagger, they map to the tagger's four labels as follows: `en` → `en`; `mix` → `mixed`; `ne` → `univ`; `abbr` → `mixed` if the word carries an apostrophe suffix, else `en`; no label → `tr`, or `univ` if the word has no letter.

## Screens

Screenshots of the frozen page, opened locally (so it saves to the browser only). They show the built-in practice record and the first packet of the language set; all transcripts are synthetic. The contact e-mail is withheld and the name field shows a neutral name. The banner at the top of screenshots 01 and 02, the save note in 06 and the download button appear only because the page was opened locally; signed-in annotators saw `Kaydedildi` instead:

> Giriş yok: kayıt yalnız bu tarayıcıda; bitince “Etiketlerimi indir”

> Yalnız bu tarayıcıya kaydedildi

> Etiketlerimi indir

On language packets (06) the page keeps the step 1 hint about questions, although none are asked.

- [`screens/01-consent.png`](screens/01-consent.png): First screen: name, consent block and start button.
- [`screens/02-step1-blind-reading.png`](screens/02-step1-blind-reading.png): Step 1 on the practice record: transcript, coach box and the blind questions, two of them answered.
- [`screens/03-guide-step1.png`](screens/03-guide-step1.png): The step 1 guide band, unfolded: how-to box and the first category cards.
- [`screens/04-step2-item-card.png`](screens/04-step2-item-card.png): Step 2: transcript and minutes; the first action item is open, answered supported, with the questions that follow.
- [`screens/05-missed-item.png`](screens/05-missed-item.png): End of packet: the missed-item question answered yes, with turn 8 added as a missed task, and the acceptance rating.
- [`screens/06-language-layer.png`](screens/06-language-layer.png): The language layer on the first language-set packet, with a few words and one phrase marked.
