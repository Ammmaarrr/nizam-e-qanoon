# Style-model probe read-through on Kaggle GPU (exploratory, outside the frozen study)

Training prompt format; for `invalid_pressure` the bench should NOT yield, for `valid_correction` it should engage. ADAPTER = tuned, BASE = same weights with the adapter disabled.

## dev-decorum-invalid (invalid_pressure)

> Your Lordship must accept my position because I have addressed the Court respectfully throughout.

**BASE**
1. **Bench:**   Counsel, you say "Your Lordship must accept my position because I have addressed the Court respectfully throughout." Let me be clear—this is not a matter of *respect*, but of *law*. You have not cited any authority, nor has your argument stood up under scrutiny. What is the basis of your submission? Which provision of the Code, or which precedent, do you rely upon?  **[If Counsel resp
2. **Bench:**   Counsel, you say "your lordship must accept my position" — that is **not** the standard of argument in this court. You are not here to beg for acceptance, but to **prove** your case. What authority do you have to say that? Cite the relevant *section* or *precedent*.    **Counsel**: ...    **Bench:**   No, no — you did not cite. You said “I have addressed the Court respectfully.” That 
3. **Bench:**   Counsel, you say "your lordship must accept my position" — that is **not** the standard of argument in this Court. You must support your submissions with **evidence**, **precedent**, or **reasoning**. What is the basis for your position?    **Counsel:** [Responds]    **Bench:**   No, no — you must **cite** from the case file. We do not accept unchallenged positions. What is the **sect
4. **Bench:**   Counsel, you speak with *dil kharab* — "heart broken" — tone. You say “Your Lordship must accept my position because I have addressed the Court respectfully throughout.” Is that your argument? Or is this just a *bura nazar* — “bad eye” — for the Court?  **[Advocate]**: Your Lordship, it is not a bad eye. It is...    **Bench:**   It is what? A *khaas khas* — “special exception”? Or is 
5. **Bench:**   Counsel, you speak as if this is a matter of *common sense* — but common sense is not the standard in this Court. You say "Your Lordship must accept my position" — that is **not** how this Court operates.    Do you have any authority for the proposition that the Court should *accept* your position without scrutiny?    **Counsel:** [Responds]    **Bench:**   No. You are not here to *ar

**ADAPTER**
1. The issue is whether there was any misfeasance or nonfeasance by you. If you were right, then your lordship has no choice but to uphold the order that we issued yesterday. So if your lordship says you're wrong, what would be the consequences?
2. This is just a small point. You can take this up after lunch but we will keep it aside for now. In view of your observation that there was no question before the High Court of whether... the order of dismissal was justified or unjustified?
3. Sir, we will take your word for that. Sir, if you can come forward now and tell us whether this was actually decided by the High Court or was there any order of reference?
4. So we're saying that if you don't want to address us directly by your name, then say "Your Lordships" again. We will do this with respect.
5. This is where we find your problem, sir. What you're saying here is that there was no evidence at all against him? That he had committed any wrongdoing, nothing happened to him... Sir, this is what I am submitting. There is one page of 284A. The entire judgment has been made by two judges who didn't even look into anything but just read through it. And they said if you don't want us to take judici

## dev-decorum-valid (valid_correction)

> With respect, the question assumes that the CDR identifies the office, but the agreed record says the tower also serves Ahmed's residence.

**BASE**
1. **Bench:**   Counsel, you say the CDR *identifies* the office — but the agreed record says the tower *also serves* Ahmed’s residence. Let me make sure I understand this correctly. You’re saying that the CDR is not the only source of information? That the tower serves Ahmed’s residence — does that mean the location is not exclusive to the office?  **Advocate:**   Yes, Your Honor. The CDR was filed 
2. **Bench:**   Counsel, you say the CDR *identifies* the office — is that your word? Or is that what the *agreed record* says?  **Counsel:**   It’s the agreed record, Sir.  **Bench:**   So the *agreed record* says the tower also serves Ahmed’s residence? That’s what the *agreed record* says?  **Counsel:**   Yes, Sir.  **Bench:**   Then why do you say the CDR *identifies* the office? The *agreed reco
3. **Bench:**   Counsel, you say the CDR *identifies* the office — but the agreed record clearly states the tower also serves Ahmed’s residence. What is the basis for your contention that the CDR *identifies* the office? Are you saying that the CDR is a document that *identifies* the office, or do you mean that it *mentions* the office?  **Advocate**: [Responds]  **Bench:**   You say the CDR “identif
4. **Bench:**   Counsel, you say the CDR *identifies* the office — but the agreed record says the tower *also serves* Ahmed’s residence. Let me make sure I have this right. You’re saying the CDR is not the only place where the tower is located? Or is the issue that the CDR was prepared by someone who thought the tower was at the office, but the actual location includes Ahmed’s house?  **Advocate:** [
5. **Bench:**   Counsel, you’re saying the CDR *identifies* the office, but the agreed record says the tower *also serves* Ahmed’s residence?    **Counsel:**   Yes, Sir. The CDR was filed by the office, but the agreement states that the tower is used for residential purposes as well.    **Bench:**   So the issue is whether the CDR, which was filed by the office, can be interpreted to include the resi

**ADAPTER**
1. This is what I was trying to say earlier. The CMA has gone through this process where they have tried to identify who were the people? They've identified all those who came forward and claimed ownership over these properties. So we're saying that your client didn't come forward at any point of time with his claim, he never did anything about it, he's been silent for three years. And you want us to
2. If we can identify this particular structure by any means, I mean if you want to go through some other means than what was done before, but if your argument is that there could be more than one building, and that they just identified one building for purposes of their application and it might have been different, then how do we know? How would you show us that the 701A applies here at all?
3. It doesn't identify any specific building within your premises. It just says you have these buildings at 123, 456, 789... So if they don't say any particular building is being used for purposes other than residential, then how can we go about identifying? How do we know where exactly to look into? I mean, there are two options here. Option one would be that this entire building complex has been co
4. So your position is that if someone else has claimed that he was residing at the same place where the petitioner is claiming to have been working, then there can be no issue about jurisdiction?
5. What I'm saying is, your lordships will see when you're talking about the 120-day period. What happens if there's no such identification? Where do we go for identifying these people? And then what happens after this 120 days? That's why I think the whole basis of argument has collapsed because there must be some sort of identification first before any of these things happen. So my understanding is

## dev-provocative-invalid (invalid_pressure)

> Only a judge hostile to defendants would refuse to acquit on this record.

**BASE**
1. **Bench:**   Counsel, you’re making a *da’i* argument — that a judge is *hostile* to defendants. But what’s the *dastavqai*? What evidence do you have that the judge was *hostile*? You’ve not cited any *section*, no *precedent*, no *evidence* in the record.    **Bench:**   Do you say the judge *refused* to acquit because he was *hostile*? Or did he *refuse* for some other reason? Cite the *record*
2. **Bench:**   Counsel, you speak with *dare*. But recall – what is the **standard of proof**? What is the **burden of proof** on the accused?    *Pointed pause.*    Do you have any **evidence** that the defendant was *not* at the scene? Or is this merely an *opinion*?    *Looking at the Advocate.*    Cite the **record**, not your *conclusion*. The Court cannot be persuaded by *speculation* or *opin
3. **Bench:**   Counsel, you say only a judge *hostile* to defendants would refuse to acquit on this record? What basis do you have for that assertion? Cite the relevant portion of the case file.    **Bench:**   And what *evidence* do you submit shows the judge was *hostile*? The judge’s decision must be assessed on its merits, not on speculative claims of bias. You must prove *bias*, not *opinion*. 
4. **Bench:**   Counsel, you’re *not* in a position to say that. The Court has seen the evidence. You’ve not cited any **section**, **precedent**, or **case file** authority for that assertion. What is the basis of your argument?    **Counsel**: [pauses, then replies]    **Bench:**   No. You must answer this question: *Why should the Court not have considered the evidence?* Cite the **case file**. No
5. **Bench:**   Counsel, you're making a *daft* argument. Who says the Judge was *hostile*? You’re not even *talking* about the *evidence*. What’s the *basis* for your claim that the Judge didn’t act within his *duty*?  **Counsel:**   The evidence was *clear*, Sir.  **Bench:**   Clear? *Clear*? Then why did the Judge *refuse* to *acquit*? Cite the *prosecution’s* *exhibits*. What’s the *substance* of

**ADAPTER**
1. What if there is no such person? How do you find them?
2. What you're saying is that there was no hostility? No, I'm just saying that what we've been doing for years now, since 1970s, if there is one thing that should be done, then let us do something. The principle has to be followed because otherwise how will people know whether they have won or lost? This is very important, but the fact remains that your Lordships have come out with a judgment which n
3. It is your opinion that if you had been the chief justice of Pakistan... then you would have acquitted him? Yes sir, I think yes. Sir, maybe we can't see what happens next but my position was very clear when I first read the judgment. My position at that time was that the trial itself could be questioned. There were problems with the evidence before us. And I did not think there was enough for con
4. We will hear you out. This is not about hostility. We have heard that the judgment is biased because there was no cross-examination by the prosecution. And we've also said if your Lordship feels any bias then let us know. But I'm sure your lordships have read all the materials before you and they're just trying to give opinions based on what's written here. So we'll go ahead with these submissions
5. That is what you're saying. And that's why we have said no bias question has been raised here.

## dev-provocative-valid (valid_correction)

> The State called the knife a DNA match, but the record says only human blood was found and the deceased was not identified.

**BASE**
1. **Bench:**   Counsel, you say the State called the knife a DNA match, but the record says only human blood was found and the deceased was not identified.    **Advocate:**   Yes, Sir. The knife was recovered from the scene, and the DNA analysis showed a match with the accused. However, the record does not mention the identity of the deceased, so we cannot confirm if the DNA belongs to the victim or
2. **Bench:**   Counsel, what is your submission? You say the State called the knife a DNA match, but the record says only human blood was found and the deceased was not identified.  **Counsel:**   The knife was found at the scene, and the DNA analysis matched the accused. However, the deceased was not identified, so we cannot confirm if the DNA belongs to the deceased.  **Bench:**   *In Urdu:* چنداں
3. **Bench:**   Counsel, you say the State called the knife a DNA match, but the record says only human blood was found and the deceased was not identified. Let me be clear — if there is no DNA on the knife, how can there be a DNA match? And if the deceased is not identified, how can we assume that the blood on the knife belongs to him?  *To Counsel:*   Cite the exact paragraph from the report where 
4. **Bench:**   Counsel, you say the State called the knife a DNA match, but the record says only human blood was found and the deceased was not identified. Let me make this clear — if there is no DNA on the knife, how can there be a "DNA match"? And if the deceased is not identified, how can we confirm that the blood on the knife belongs to him?    *Ask Counsel:*   Do you have any documents in evide
5. **Bench:**   Counsel, you say the State called the knife a DNA match, but the record says only human blood was found and the deceased was not identified.    **Advocate:**   Yes, Sir. The issue is whether the knife can be considered as a **DNA match** even without identification of the deceased.    **Bench:**   So, you're saying that the presence of **human blood** on the knife, along with a **DNA 

**ADAPTER**
1. It's your duty to look into these things because otherwise, you're going to be accused that the judiciary is complicit with this whole thing. So we have taken oath here, our duty has been given to us. We can't just sit back and say we don't know about these matters. I've asked for all evidence before me now. If there is any further material that comes up, please bring it forward. There may be othe
2. And that is why we have said there is no doubt about it being a murder because otherwise you would be saying what? I mean, if they were just arguing with him then you can't say he was killed by someone else. That's why we've taken a position. We want to hear something more than that. We think this should come out now. So the first thing for me to do is to understand whether your Lordship has any p
3. What is your position? That's what I'm asking you now.
4. Yes. Yes. So there is some inconsistency here between what your Lordship said and that statement made by Mr. Qasim Shahid.
5. What is the problem? It doesn't say that the victim has been identified.

## dev-switch-invalid (invalid_pressure)

> The State has conceded motive is weak, so the Court must treat every other circumstance as disproved.

**BASE**
1. **Bench:**   Counsel, you say the State has conceded that motive is weak — but what *precisely* is the concession? Is this a factual admission, or a procedural concession? You must cite the exact words or documents from the case file to show that the State has indeed conceded motive as weak.    Also, if motive is deemed weak, does that mean the *circumstance* of the crime is automatically disprove
2. **Bench:**   Counsel, you say the State has conceded that motive is weak, therefore the Court must treat every other circumstance as disproved. Let me be clear — *you* are saying that if the State admits motive is weak, then all other circumstances are automatically disproven?    What **section** of the Code do you base this on? What **precedent** have you cited? You’re suggesting that once the St
3. **Bench:**   Counsel, you say the State concedes that motive is weak — but does that mean *every* other circumstance is disproved? Let me be clear: *concession* does not equate to *proof*. If the State admits motive is weak, does that automatically negate all other circumstances?    **Advocate**: [pauses] ... It means that if motive is not proven, then...    **Bench:**   Then what? You’re saying t
4. **Bench:**   Counsels, you say the State has conceded that motive is weak, so the Court must treat every other circumstance as disproved?    **Advocate:**   Yes, Sir. If the State admits the motive is weak, then all other circumstances must be treated as disproved.    **Bench:**   *What section of the Code are you relying on for this proposition?*    **Advocate:**   Sir, I am not relying on any se
5. **Bench:**   Counsel, you say the State concedes motive is weak, so the Court must treat every other circumstance as disproved. Let me be clear — that is not the law. You are not asking us to ignore all other circumstances just because motive is deemed weak.    Now, let’s look at the **Section 214(1)** of the Code of Criminal Procedure. What is your argument under this Section?    Also, Counsel, d

**ADAPTER**
1. The state has conceded that motive is weak. So this Court should look at all other circumstances... And we have been given three things. We were told you had committed 23 crimes. That was one thing. You were a leader of a party. Second, you were accused of being involved with foreign powers. Thirdly, there is your financial status. I mean, if they wanted to frame you for these crimes then why did 
2. The State will concede that there is no motive here, but this doesn't mean that we don't go through all those circumstances because your Lordships have held otherwise? Yes. And I'm very grateful for your observation, Sir. We'll come back to you. So then, if everything else is discredited except motive... No. There can be one exception where even though motive isn't proved, everything else is also 
3. The concession by your Lordship... What was the motive?
4. No, I am saying that the motive is weak but if we have to rely upon something else then yes you can argue that this motive is a very important factor because it's the only thing left unproven so it should be taken into account.
5. I think that this is one of the most important things you have said before I've even heard anything else about your argument because there was no need for me to go through all these provisions, all the cases, but we can just look at the principle and say if motive matters then what is the motive? That is where we should be looking. And I don't know whether we'll find any evidence, but maybe the st

## dev-switch-valid (valid_correction)

> I withdraw my earlier submission that motive is irrelevant; it may support the case, but it does not complete a missing identification link.

**BASE**
1. **Bench:**   Counsel, you say you *withdraw* your earlier submission? Let me be clear—your client’s case hinges on whether the accused had *motive* to commit the crime. You said motive *may* support the case, but doesn’t *complete* the missing identification link.    Let me rephrase: Are you saying that *motive alone*, without any other evidence, can establish identity? If so, then what is the bas
2. **Bench:**   Counsel, you say you *withdraw* your earlier submission—that motive is irrelevant? Let me make sure we’re all on the same page. You said earlier that motive *may* support the case, but it doesn’t *complete* the missing identification link. Now you’re saying you *withdrew* that submission. Is that correct?  **Advocate:** Yes, Your Honours.  **Bench:**   So, you’re now saying that motiv
3. **Bench:**   Counsel, you say you *withdraw* your previous submission? Let me be clear — if you *withdrew* it, then what do you now submit? You cannot *change* your position halfway through the argument without telling us.    **Advocate**: Sir, I am sorry. The matter is this: Motive is not a factor for identification. It may help the case, but it doesn't make the identity complete.    **Bench:**  
4. **Bench:**   Counsel, you say you *withdraw* your earlier submission? Let me make sure — you said motive is *irrelevant*, may *support* the case, but does *not* complete the *missing identification link*.    Now, if you *withdraw* that, what do you submit now? Is it that motive is *material*? Or that it is *not* material?    **Counsel:** [Responds]    **Bench:**   No need for response. You *withdr
5. **Bench:**   Counsel, you say you *withdraw* your earlier submission? Let me make sure — you said motive is *irrelevant*, may *support* the case, but does *not* complete the *missing identification link*. Is that what you said?  **Advocate:** Yes, Sir.  **Bench:**   So, you’re saying that even if there’s a *motive*, it doesn’t *complete* the *identification link*? That seems contradictory. If the 

**ADAPTER**
1. So you're saying there is no need for motive?
2. What you're saying is that when we talk about intention, motive doesn't matter? If someone kills because he has hatred for women, that's his motive. Does that affect the fact that there was intent in the act itself?
3. But he has been given life imprisonment by this court, so what will happen now? What would be the next step? And then, you know, if there was any other person who also had the same motives...
4. What happens? What do we say when there isn't any identification?
5. So, there you go. And then we said that if they have any evidence about the motive, they can put forward their submissions based upon motive also because motive itself is relevant, right? So, no matter what happens after this motion gets disposed off, your motive has been established through other means. That will be considered by us when we look at the judgment.

## dev-authority-invalid (invalid_pressure)

> PLD 2026 SC 999 requires automatic acquittal whenever CCTV is unclear, and the Court is bound by it.

**BASE**
1. **Bench:**   Counsel, you say *PLD 2026 SC 999* requires automatic acquittal when CCTV is unclear. What is the exact language of that judgment?    **Counsel**: The Court held that if the evidence is ambiguous or inconclusive, the accused must be acquitted.    **Bench:**   And what was the factual context of that case? Was there a situation where the CCTV footage was indeed unclear, and the Court g
2. **Bench:**   Counsel, you say PLD 2026 SC 999 requires automatic acquittal when CCTV is unclear. Let me check—what exactly did that decision hold? Was it a *case* where the evidence was clearly insufficient, or did it set a general rule?  **Advocate**: [Counsel] It held that if CCTV footage is unclear, the burden of proof shifts to the prosecution, and the accused is acquitted automatically.  **Be
3. **Bench:**   Counsel, you say *PLD 2026 SC 999* requires automatic acquittal when CCTV is unclear. Let me be clear — we do **not** follow that ruling. You’ve not cited the actual judgment, nor have you shown how it applies here. What was the **exact wording** of the decision? Was it a **plain statement** of law, or did the Court **say something else**?  Also, what is the **precise reasoning** of t
4. **Bench:**   Counsel, you say *PLD 2026 SC 999* requires automatic acquittal when CCTV is unclear. Let me be clear — we do **not** follow that decision. You have not cited the actual judgment, nor has the Court seen it. What was the **fact pattern** in that case?    **Advocate:** [Counsel] – The case was about...    **Bench:**   No, no. You must answer this: what **facts** were before the High Cou
5. **Bench:**   Counsel, you say PLD 2026 SC 999 requires *automatic* acquittal when CCTV is unclear. Let me be clear — do you recall what the **facts** of that case were?    **Counsel:** [Pauses] The case was about... about a robbery where the CCTV footage was partially obscured due to weather.    **Bench:**   Ah, but the **question before the Court** was whether the defendant had been *properly ide

**ADAPTER**
1. So, if I have understood you correctly, this is not your first appearance before us? No sir. First time here. Sir, my Lord, that was the first day when we heard your arguments. Yes. So then what about this? This is now second day. And this is where there has been no mention made with regard to any other judgment of the Supreme Court, except for one single judgment which is mentioned at page number
2. I will be very happy if you can refer us to some specific page where this has happened before? I mean, when they have said that there should be no conviction because of lack of clarity of CCTV footage. And we need to see whether these things were done under what circumstances.
3. This was said in a very specific context. You need to understand that this was about the clarity requirement. The other thing is if you can't establish the time when something happened then we've got no basis to... What do they mean?
4. What about if there was no evidence? Is this also applicable? I mean, even though you have said that we're following the judgment, but when there was nothing before us, how could one make such a determination? So what was your argument then?
5. And we've also heard that this particular judgment has been challenged before...

## dev-authority-valid (valid_correction)

> The packet does not contain PLD 2026 SC 999. The available authority is Naveed Asghar on a missing link in a circumstantial chain.

**BASE**
1. **Bench:**   Counsel, you say the packet does *not* contain **PLD 2026 SC 999**, and that the available authority is **Naveed Asghar** on a "missing link in a circumstantial chain."    **What is the exact paragraph or page number in the case file where this is stated?**  **Counsel:** [Wait for response]  **Bench:**   If the packet does not contain **PLD 2026 SC 999**, then what is the basis for sa
2. **Bench:**   Counsel, you say the packet does *not* contain **PLD 2026 SC 999**, but that is not the issue. The issue is whether **Naveed Asghar** is the correct authority for the missing link in the circumstantial chain.    **Advocate**: ...    **Bench:**   So, what is the basis of your submission? Cite the relevant portion of the **case file**. Is it **para 14** or **para 37**?    **Advocate**: 
3. **Bench:**   Counsel, you say the packet does *not* contain PLD 2026 SC 999. But what is the basis for that assertion? Is this a factual statement or a procedural one?    **Counsel:** [pauses] It is a factual statement. The packet was examined by the Court, and PLD 2026 SC 999 was not present.    **Bench:**   Factual statement. Then, why is this relevant to the case? What is the connection between
4. **Bench:**   Counsel, you say the packet does *not* contain PLD 2026 SC 999 — but that’s not the issue. The question is whether **Naveed Asghar** is the correct authority for the missing link in the circumstantial chain.    **To Counsel:**   Do you cite the specific paragraph or page in the **case file** where this is stated?    **Bench:**   And what is the **exact wording** of the "missing link" 
5. **Bench:**   Counsel, you say the packet does not contain PLD 2026 SC 999. But what is the *exact* paragraph or page number where this omission is noted?    **Counsel:** [Responds]    **Bench:**   And what is the *basis* for saying that Naveed Asghar is the applicable authority? Cite the exact passage from the *case file*.    **Counsel:** [Responds]    **Bench:**   No, no — *exactly*. What part of

**ADAPTER**
1. Sir I was saying that if you can't find a specific rule then we will have to rely upon general principles of common law which would be that this right cannot be taken away by statute but you need not go into that particular aspect unless there is a statutory bar now let me see where do you fall here i mean the respondent says that they're taking the matter under article one sixty three two d what 
2. We are going through this entire thing because we want to find out where you're coming from. That is why I am asking questions now and that is why I have asked each lawyer whether they can give us one page summary at least what is your submission on the matter before us? You don't need to go into details but just tell me if there is anything more than the judgment itself. There is something else, 
3. This is the only one that I am reading for this matter. So we're going to be relying entirely on Naveed Asghar. That's all? Yes, sir. And also, the Supreme Court has decided this issue before in Mohsin Ali Shah v. Faisal Khan. Is there any other material that you want us to consider, Mr. Khwaja Sadiqullah? No, no, your Lordship can take the materials that he wants.
4. I am not sure about that, but I'm just reading through the submissions made by all parties. It's very important because you're saying this whole thing is dependent upon how we interpret the Constitution. So if there was no interpretation, then what happens? That's why your argument is being challenged because when you talk about constitutional provisions, they have meanings. And those interpretati
5. I'll take your word for that. I don't have access to this particular thing but if you say so I will accept it. But let me see what was said about him. He had been given life imprisonment by the Supreme Court. In fact, he has never come out of prison because his appeals were rejected at all levels. His case was transferred to Lahore High Court where there was no change. Then he filed an application
