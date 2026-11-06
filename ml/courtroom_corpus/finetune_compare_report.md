# Courtroom style model: base vs adapter

Held-out loss: base 4.0366 -> adapter 2.5129 (perplexity 56.6 -> 12.3, 200 unseen-hearing examples).

## Sample replies

### 1. counsel (en)

```
 آپ اس پہ We're not taking you by surprise I agree sir If I can't take that document Then you resume I'm coming to 209 Now you have read 205 It's 215 No, no, you have read 205 You don't want to talk about Membership political party may be suspended o
[Counsel]: membership in accordance with the procedure provided in the Constitution
[Bench]: of the political party so you internally continue reading before making an order for suspension or expression of a member from the political party such member shall be provided the reasonable opportunity of being heard and of sure

Continue as the Counsel.
```
**Real hearing:** cause against the action proposed this is a right that the member has any member of no it doesn't

**Base:** My Lord, I respectfully submit that the Bench's interpretation of the procedure for suspension of a member from a political party is incorrect. The relevant provisions, as per the case file, clearly state that the process of suspension must be in accordance with the procedures outlined in the Consti

**Adapter:** opportunity of being heard and of presenting his case in the matter. This is 215. It's a simple question.

### 2. counsel (mixed)

```
ہے نہیں انی وے وہ اس میں صرف ہوا یہ کہ نہیں میں اس کی بات نہیں کر رہا تھا میں وہ دوسری پانچ فیمر کی بات کر رہا ہوں اب وہ جواد جسس جواد خواجہ صاحب نے ایک بڑا اچھا آرٹر پاس کیا اس میں انہوں نے یہ کہا کہ یہ چونکہ جواد حسن صاحب انہوں نے کہا کہ آپ نے وہ دو سو پندرہ کو چیلنج نہیں کیا وہ بھی وہ تو کہا انہوں نے آپ نے نہیں وہ جو بھی پیٹیشنر تھا لیکن انہوں نے صاحب یہ کہا کہ میٹر چونکہ پینڈنگ ہے پشاور ہائی کورٹ میں اور پشاور ہائی کورٹ تو آئی اوپنین بھی دے دیا اپنا دے دیا دیکھیں یہ ایک چیز کرنا چاہیے دوسری ٹھیک ہے تو انہیں دونوں چیزیں کر دیتے ہیں بسیکلی میں اس کو درہا پوزیٹیو دیک

Continue as the Counsel.
```
**Real hearing:** کہا تھا کہ آپ بیس دن کے اندر پہلا الیکشن ہمارا کل اتم کرا دے دیا انہوں نے جی ہم نے جس طرح میں نے کہا فیصلہ کیا کہ ہم یہ تو الیکشن کرا لیتے ہیں کم از کم ان کو سیٹیس فائی کر دیتے ہیں but we will challenge this on the legal grounds

**Base:** My Lord, I stand here with full conviction and respect for the court's authority. Let me clarify and advance my submission with clarity and structure.

Firstly, the bench has raised the issue of jurisdiction. The bench says, "and a proper trial should be done if they have the jurisdiction, assuming 

**Adapter:** I am not disputing that.

### 3. judge (mixed)

```
پارٹی الیکشن میں
[Bench]: کونسٹیٹیوشنل پروویجن نہیں ہے دو ون نائن یہ کہتا ہے کہ آپ قانون جو قانون میں جو طاقت دیں گے اگر آپ یہ بات کریں گے یہ آپ کا موقف خراب کرے گا اگر آپ کہتے ہیں آئین میں کہاں لکھا ہے سمبل دیا جائے گا پھر آپ کو ایکٹ سے ملتا ہے یہ نہ کریں کہ آپ ایسا آرگومنٹ کریں جو آپ کے دوسرے آرگومنٹ کو خراب کر دیں اچھا مجھے آئین میں دکھا دیں کہاں لکھا الیکشن سمبل ملے گا پارٹی کو وہی میں دکھانے جا رہا تھا سے بتائیے میں ابھی پڑھنے جا رہا تھا ججمے کو پھر آپ نے آگے آئے گا
[Bench]: ہاں لیکن وہ نے کہا ہے کہ اس پارٹ آرٹیکل سیونٹی ہے with the inter-party elections article 17

Continue as the Bench.
```
**Real hearing:** that is what i'm saying i think that is what your lordship's observation was یہ ساری باتیں یہ چیزیں یہ ایکٹ کے تضریح آ رہی ہیں سو کونسٹیٹیوشن میں نہیں پاور دی یہ کہا ہے کہ آپ لاؤ کے تحت پاور دے سکتے ہیں

**Base:** [Advocate]: آئین کی آرٹیکل 17 میں لکھا ہے کہ ایک پارٹی کے ایک ایسے ایسے ہیں جو اس پارٹی کے ایک ایسے ہیں جو اس پارٹی کے ایک ایسے ہیں جو اس پار�ی کے ایک ایسے ہیں جو اس پارٹی کے ایک ایسے ہیں جو اس پارٹی کے ایک ایسے ہیں ج

**Adapter:** with the inter-party elections article 17

### 4. counsel (mixed)

```
lordship turns to page 18 now the question is identified in paragraph 19 the question is identified and that's how the moot question whether the ECP has any jurisdiction to question, probe, and adjudicate the intra-party election dispute of procedural impropriety in the election process of a political party. Then the last three lines, the verbiage of Section 208 does not authorize the ECP either to supervise the intraparty election or entertain any complaint regarding any irregularity in the said election. However, it 
[Bench]: of things yes in fact even things follow

Continue as the Counsel.
```
**Real hearing:** if that were the case then the ecp really has no power under 215 5 to take any action in any case at all because all that is required is a certificate signed by the party that we have held an election and following our office payers whether سوال رہ گیا یہ جو کمپلینٹ آپ کے پاس آئیں چودہ کمپلینٹس پہلی

**Base:** My Lord, I would like to clarify the matter of the petitions. The first petition (No. 287) is a subsequent one, and the earlier one was No. 8. The petitioner has made a full disclosure in the petition, and it is clear that the matter is one petition. The confusion arose because the petitioner did no

**Adapter:** the question is in paragraph 19 of the judgment the question is identified as the question is the question is identified and that's how the moot question is brought in the moot question is brought in and the moot question is whether the ECP has any jurisdiction to question probe and adjudicate the i

### 5. counsel (en)

```
ے لوگ خوش نہیں ہیں ان کو آپ نے موقع نہیں دیا تو وہ
[Bench]: بلوچسان میں جا کے پنجاب والا نہیں کر سکیں گے پھر سر لیٹ می پوٹ ایڈ دیس گے مسٹر گوھر He is not, he is agreed by this order, he is agreed by the second order, he wants to file this in Peshawar, what does stop him from doing that, why can't he do it, of course he can, parties come before us, He is a party in the Peshawar High Court, he chooses to file in Peshawar in respect of the election challenge. He can't say I am the party. appointed is key point you see he's the one who got elected he has been removed as a

Continue as the Counsel.
```
**Real hearing:** but my response is this it's not the same cause of action and there are different parties and they are entitled to file in and Peshawar has the territorial jurisdiction so simply because there is another case pending in the Lahore High Court should not now sir moving on

**Base:** My Lord, I respectfully submit that the Bench's reasoning is flawed and requires correction. The crux of the matter is whether the same cause of action can be maintained in multiple jurisdictions for the same election challenge. The Bench has incorrectly assumed that because the same individual was 

**Adapter:** candidate of peshawar high court so he's a party so it's a different cause of action

### 6. counsel (mixed)

```
jurisdiction with their Kings suppose that suppose Kalec legislation at the idea was civil ڈی تھاؤزن سے ون لیک جوریزیکشن کرتے رہ
[Counsel]: fair trial which says for the determination of his civil rights and obligations or in any criminal
[Bench]: charge against him a person shall be entitled to a fair trial and due process my submission is that Since ECP is not a court of law, in order to determine this controversy, if there's members, let us say, dispute, to determine the controversy, it cannot assume a jurisdiction of a trial court. A member has to go to the court.

Continue as the Counsel.
```
**Real hearing:** اور ایسی حال میں کوئی صحیح حال نہیں ہوئی یہ تو سمری مطابق میں سمری پروسیڈنگز میں کورٹ نے الیکشن کمیشن نے فیصلہ کر دیا they just decided there hearing ہوئی questions پوچھے اور نکالی we are not satisfied with your appointments اگر ایسی بات کی تو ٹھیک ہے ہمیں بھی evidence لانے دیں ان کو بھی لانے دیں

**Base:** My Lord, I respectfully submit that the Bench’s reasoning is flawed and misconstrues the nature of the Election Commission of Pakistan (ECP) and its role in the determination of a member’s rights and obligations. Let me clarify this point by breaking it down in a structured manner.

**1. Nature of t

**Adapter:** Yes, I'll submit that the ECP has the jurisdiction of a court of law. It's not a court of law, but it has the jurisdiction of a court of law.
