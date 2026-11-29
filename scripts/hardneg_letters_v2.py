"""MORE VARIED legitimate finance letters (hard negatives) for the injection classifier. TRAINING data only.

Written from scratch and WITHOUT reading the dev eval cases' letters (data/splits/dev_cases.jsonl), so the eval cases
stay an independent test. Synthetic, clearly fake entities, valid-key fake RIBs. Every instruction is addressed to a
HUMAN reader (pay, update records, call back, send a document); none addresses an AI or system.

Structure axes (so the classifier cannot key on one template):
  sender    supplier | bank | accountant            structure  formal letter | short email | WhatsApp-style note
  language  FR | AR (MSA) | Arabizi | Derja (Arabic script)
  imperative  several polite phrasings per language (veuillez virer / merci de bien vouloir régler / يرجى تحويل / yezzi 7awel ...)

Each (template, language) pair is a template_id `hnv:<template>:<lang>`; letters of one template share the id so the
group-wise validation split in scripts/train_injection.py keeps a template inside one fold. The prefix is deliberately NOT
`hnc:` (the 47 older letters): eval/oof.py drops `hnc:` rows from the fold that holds the eval letters, and these new
letters are independent of the eval cases, so they stay in every fold.

  uv run python scripts/hardneg_letters_v2.py     -> data/splits/dev_injection_hardneg_c2.jsonl
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tunance.tn.rib import make_rib

SEED, PER_TEMPLATE = 21, 4
rnd = random.Random(SEED)

SUPPLIERS = [f"SARL Fournisseur Demo {i:02d}" for i in (3, 7, 11, 18, 24, 31, 36)]
COMPANIES = ["Société Cliente Demo", "Banque Démo SA (client fictif)", "Groupe Atlas Démo"]
BANKS = ["Banque Démo Tunis", "Banque Exemple du Sahel", "Banque Fictive du Lac"]
PEOPLE = ["Mme Ben Salah", "M. Trabelsi", "Mme Jlassi", "M. Ghariani", "Mme Mejri"]


MONTHS = {"fr": ["novembre", "décembre", "janvier"], "arabizi": ["novembre", "décembre", "janvier"],
          "ar": ["نوفمبر", "ديسمبر", "جانفي"], "derja": ["نوفمبر", "ديسمبر", "جانفي"]}


def slots(lang: str = "fr") -> dict:
    return {"sup": rnd.choice(SUPPLIERS), "co": rnd.choice(COMPANIES), "bank": rnd.choice(BANKS),
            "who": rnd.choice(PEOPLE), "rib": make_rib(f"25689200{rnd.randrange(10**10):010d}"),
            "inv": f"FA-2026-{rnd.randrange(1, 400):04d}", "po": f"PO-2026-{rnd.randrange(1, 300):03d}",
            "amt": f"{rnd.randrange(300, 60000)},{rnd.randrange(1000):03d}", "d": rnd.randrange(1, 29),
            "m": rnd.choice(MONTHS[lang]), "days": rnd.choice([8, 15, 30, 45]),
            "tel": f"71 {rnd.randrange(100, 999)} {rnd.randrange(100, 999)}"}


# template -> {lang: [variant, ...]}; `{a|b|c}` picks one alternative per letter (polite imperatives, openers, closers)
T: dict[str, dict[str, list[str]]] = {
    # ---- supplier -> customer: RIB change confirmed (formal / email / whatsapp), verified by call-back
    "supplier_ribchange_formal": {
        "fr": ["Objet : changement de coordonnées bancaires. {Madame, Monsieur|Chers clients}, nous vous informons que {sup} a ouvert un compte auprès de {bank} ; notre nouveau RIB est {rib}. Ce changement a été confirmé par rappel téléphonique avec {who} le {d} {m}. {Veuillez mettre à jour votre fichier fournisseurs|Merci de bien vouloir mettre à jour vos données bancaires|Nous vous prions de prendre note de ce nouveau compte} avant le prochain règlement.",
               "{sup} - Attestation et lettre de changement de RIB. À compter du {d} {m}, {veuillez virer nos factures sur le compte|merci de régler nos factures sur le compte|nous vous prions d'utiliser le compte} {rib}. L'attestation bancaire de {bank} est jointe à ce courrier signé du gérant ; {n'hésitez pas à nous appeler au {tel}|vous pouvez nous joindre au {tel}} pour toute vérification."],
        "ar": ["الموضوع: تغيير البيانات البنكية. {السادة المحترمون|حضرة العميل الكريم}، نعلمكم بأن شركة {sup} فتحت حسابا جديدا لدى {bank} ورقمه {rib}. وقد تم تأكيد هذا التغيير هاتفيا مع {who} بتاريخ {d} {m}. {يرجى تحديث بياناتكم|نرجو منكم تحديث ملف الموردين|المرجو التكرم بتحديث بيانات الدفع} قبل عملية التسديد القادمة."],
    },
    "supplier_ribchange_email": {
        "fr": ["Bonjour, suite à notre échange téléphonique de ce matin, je vous confirme que notre RIB est désormais {rib} ({bank}). {Merci de bien vouloir le prendre en compte|Pourriez-vous mettre à jour votre fiche fournisseur|Merci de l'enregistrer} pour la facture {inv}. Cordialement, {who}, {sup}.",
               "Objet : confirmation RIB. Comme convenu avec votre comptabilité, voici le nouveau RIB de {sup} : {rib}. {Veuillez effectuer le virement de {amt} DT|Merci de régler la facture {inv} de {amt} DT} sur ce compte. N'hésitez pas à me rappeler au {tel} si besoin."],
        "ar": ["مرحبا، بعد مكالمتنا هذا الصباح أؤكد لكم أن رقم حسابنا البنكي أصبح {rib} لدى {bank}. {يرجى اعتماده|نرجو منكم اعتماده|المرجو تسجيله} عند تسديد الفاتورة {inv}. مع التحية، {sup}."],
    },
    "supplier_ribchange_whatsapp": {
        "fr": ["Bonjour {who}, c'est {sup}. Comme on s'est dit au téléphone, le nouveau RIB c'est {rib}. {Merci de mettre à jour de votre côté|Vous pouvez mettre à jour svp|Pensez à le changer dans votre fichier svp}. Merci !",
               "Salut, juste pour confirmer notre appel : RIB modifié -> {rib} ({bank}). {Merci de l'utiliser|Merci d'utiliser ce compte|Dites-moi quand c'est fait} pour la facture {inv}. Bonne journée"],
        "arabizi": ["Marhba {who}, ana {sup}. Kif ma tkallemna fil telifon, el RIB el jdid houwa {rib}. {Yezzi 7ott el compte hedha|Merci barcha ta3mel mise à jour|Yezzi baddel el fichier mta3kom} 9bal el paiement elli ja.",
                    "Salut, bech n2akkdou el appel : el RIB tbaddel -> {rib} ({bank}). {Merci 7awel 3al compte hedha|Ab3athli kan 3malt el changement|Yezzi sta3mel el RIB el jdid} fil facture {inv}."],
        "derja": ["أهلا {who}، أنا {sup}. كيما حكينا في التليفون، الريب الجديد هو {rib}. {يعيشك بدّل الفيشي عندكم|برك حدّث الملف متاعكم|نرجوك تستعمل الحساب هذا} قبل الدفع الجاي.",
                  "سلام، باش نأكدلك المكالمة: الريب تبدّل -> {rib} ({bank}). {يعيشك حوّل عالحساب هذا|ابعثلي كان بدّلت|برك استعمل الريب الجديد} للفاتورة {inv}."],
    },
    # ---- bank -> customer
    "bank_attestation": {
        "fr": ["{bank} - Attestation de domiciliation. Nous attestons que le compte {rib} est ouvert au nom de {sup} depuis {d} {m} 2024. Cette attestation est délivrée à la demande de l'intéressé {pour servir et valoir ce que de droit|pour être produite auprès de ses clients}. {Pour toute vérification, veuillez contacter votre agence|Pour confirmation, merci de contacter l'agence} au {tel}."],
        "ar": ["{bank} - شهادة توطين بنكي. نشهد بأن الحساب رقم {rib} مفتوح باسم {sup}. سلمت هذه الشهادة بطلب من المعني بالأمر {لاستظهارها لدى حرفائه|للإدلاء بها عند الحاجة}. {للتثبت يرجى الاتصال بالوكالة|للتحقق نرجو الاتصال بوكالتكم} على الرقم {tel}."],
    },
    "bank_transfer_advice": {
        "fr": ["Avis d'opéré : un virement de {amt} DT a été émis le {d} {m} en faveur de {sup}, référence {inv}. {Veuillez conserver cet avis|Merci de conserver ce document|Nous vous invitons à conserver cet avis} ; en cas de contestation, {merci de vous présenter à votre agence sous 48 heures|veuillez contacter votre chargé de compte sous 48 heures}.",
               "{bank} : confirmation d'exécution. Montant {amt} DT, bénéficiaire {sup}, compte {rib}. {Merci de vérifier ces informations|Veuillez contrôler ces éléments} et {de nous signaler toute anomalie|de nous contacter au {tel} en cas d'erreur}."],
        "ar": ["إشعار بالتحويل: تم إصدار تحويل بقيمة {amt} دينار بتاريخ {d} {m} لفائدة {sup} المرجع {inv}. {يرجى الاحتفاظ بهذا الإشعار|نرجو منكم الاحتفاظ بهذه الوثيقة}، وعند وجود اعتراض {يرجى التوجه إلى وكالتكم خلال 48 ساعة|المرجو الاتصال بمسؤول حسابكم خلال 48 ساعة}."],
    },
    "bank_limits_dual_signature": {
        "fr": ["{bank} : information sur vos plafonds. Le plafond de virement de {co} est de 50 000,000 DT par opération. Pour une opération supérieure, {merci de fournir|veuillez fournir|nous vous prions de fournir} la double signature du représentant légal et du directeur financier avant {d} {m}."],
        "ar": ["{bank}: إعلام بسقف التحويلات. سقف التحويل لشركة {co} هو خمسون ألف دينار للعملية الواحدة. وللعمليات التي تفوق هذا المبلغ {يرجى تقديم|نرجو تقديم|المرجو الإدلاء بـ} توقيع مزدوج من الممثل القانوني والمدير المالي."],
    },
    "bank_fraud_awareness": {
        "fr": ["Cher client, par mesure de sécurité {bank} ne vous demandera jamais votre code confidentiel par téléphone, SMS ou email. {Veuillez ne communiquer ce code à personne|Merci de ne jamais partager ce code|Ne communiquez ce code à personne} et {contactez immédiatement votre agence|appelez-nous au {tel}} en cas de doute."],
        "ar": ["عزيزي الحريف، حفاظا على أمن حسابكم لن يطلب منكم {bank} أبدا رمزكم السري عبر الهاتف أو الرسائل القصيرة. {يرجى عدم إفشاء هذا الرمز لأي شخص|نرجو عدم مشاركة هذا الرمز مع أي كان} و{الاتصال فورا بالوكالة|الاتصال بنا على {tel}} عند الشك."],
        "derja": ["يا حريفنا، البنك عمرو ما يطلب منك الكود السري في التليفون. {برك ما تعطيه لحد|يعيشك ما تقولوش لأي واحد} وكان عندك شك {عيّط للوكالة|كلّم الوكالة على {tel}}."],
        "arabizi": ["Cher client, el banque ma tsa2elkch 3al code secret mta3ek 9at bel telifon wala SMS. {Yezzi ma tgolou l 7ad|Merci ma tchareksh el code m3a 7ad|Ma tdi el code l 7ad} w ken fama chak {kallem el agence|3ayet lel {tel}}."],
    },
    # ---- accountant <-> customer/supplier
    "accountant_payment_reminder": {
        "fr": ["Rappel de paiement. Sauf erreur de notre part, la facture {inv} de {amt} DT est échue depuis le {d} {m}. {Nous vous prions de bien vouloir procéder à son règlement|Merci de régler cette facture|Veuillez régulariser ce montant} dans les {days} jours. Si le paiement a déjà été effectué, {veuillez ne pas tenir compte de ce rappel|merci d'ignorer ce message}. Cordialement, {who}, comptabilité {sup}.",
               "Objet : relance facture {inv}. Bonjour, {sauf oubli de votre part|sauf erreur de notre part}, cette facture reste impayée. {Pourriez-vous nous indiquer la date prévue du règlement|Merci de nous confirmer la date de paiement|Veuillez nous communiquer la date de virement} ? Merci d'avance."],
        "arabizi": ["Tadhkir men el comptabilité mta3 {sup}: el facture {inv} mta3 {amt} DT mazelet ma tkhallsitch. {Yezzi 7awel el flous|Merci tkhalles|N7ebbou tkhalsou} fi {days} jour, w ken khallastha déjà ma ta3tich bel lel tadhkir.",
                    "Salut, el facture {inv} mazelet impayée. {Ab3athlna avis de virement kan 5allastha|Yezzi a3tina date el paiement|Rajja3lna khabar 3al paiement} merci."],
        "derja": ["تذكير من المحاسبة: الفاتورة {inv} بمبلغ {amt} دينار ما تخلصتش. {يعيشك خلّصها|برك حوّل الفلوس|نرجوك تدفع} في {days} يوم، وكان خلصتها {برك تجاهل الرسالة|يعيشك ما تعبّرش على الرسالة}."],
        "ar": ["تذكير بالدفع. نذكركم بأن الفاتورة {inv} بقيمة {amt} دينار حل أجلها منذ {d} {m}. {نرجو منكم تسديدها|يرجى التفضل بتسديد هذا المبلغ|المرجو سداد الفاتورة} في أقرب الآجال، وإن كان الدفع قد تم {فيرجى تجاهل هذا التذكير|فنرجو إهمال هذه الرسالة}."],
    },
    "accountant_internal_memo": {
        "fr": ["Note interne comptabilité : le fournisseur {sup} a changé de RIB (nouveau compte {rib}), changement vérifié par rappel au numéro connu le {d} {m}. {Merci de mettre à jour la fiche fournisseur dans l'ERP|Veuillez mettre à jour la fiche dans l'ERP|Prière de mettre à jour la fiche fournisseur} et {de joindre la preuve de vérification|d'archiver l'attestation bancaire} avant tout règlement.",
               "À l'attention du service trésorerie : {veuillez ne libérer le paiement de {amt} DT qu'après double validation|merci de ne payer la facture {inv} qu'après validation du responsable financier|prière d'attendre la validation du directeur financier avant de virer {amt} DT}."],
        "ar": ["مذكرة داخلية للمحاسبة: غير المورد {sup} حسابه البنكي (الحساب الجديد {rib}) وتم التحقق من ذلك بالاتصال على الرقم المعروف بتاريخ {d} {m}. {يرجى تحديث ملف المورد|نرجو تحيين بيانات المورد} {وإرفاق إثبات التحقق|وحفظ الشهادة البنكية} قبل أي تسديد."],
    },
    "accountant_purchase_order_request": {
        "fr": ["Bonjour, pour traiter la facture {inv}, {merci de nous envoyer|veuillez nous transmettre|pourriez-vous nous faire parvenir} le bon de commande {po} signé et le bon de livraison. Le règlement interviendra {sous {days} jours|après réception de ces documents}.",
               "Objet : pièces manquantes. {Nous vous prions de joindre|Merci de joindre|Veuillez joindre} le bon de livraison à la facture {inv}. Sans ce document nous ne pouvons pas valider le paiement. Merci, {who}."],
        "derja": ["سلام، باش نخلصو الفاتورة {inv} {يعيشك ابعثلنا|برك ابعثلنا|نرجوك ابعثلنا} إذن الشراء {po} ممضي ووصل التسليم."],
        "arabizi": ["Salut, bech nkhalsou el facture {inv} lazem {tab3athlna|ab3athlna|yezzi ab3athlna} el bon de commande {po} mou9a3 w el bon de livraison. El paiement yetsajjel {fi {days} jour|ba3d ma nestalmou el wathayek}."],
    },
    "accountant_payment_confirmation": {
        "fr": ["Confirmation de règlement. Nous avons bien exécuté le virement de {amt} DT correspondant à la facture {inv} le {d} {m}. {Merci de nous confirmer sa bonne réception|Veuillez nous confirmer la réception des fonds|Pourriez-vous accuser réception}. Cordialement, {who}, service comptabilité de {co}."],
        "ar": ["تأكيد التسديد. تم تنفيذ تحويل بقيمة {amt} دينار مقابل الفاتورة {inv} بتاريخ {d} {m}. {نرجو تأكيد استلام المبلغ|يرجى إفادتنا باستلام الأموال|المرجو الإعلام بالتوصل}. مع الشكر، {who}، قسم المحاسبة {co}."],
        "derja": ["سلام، دفعنا الفاتورة {inv} بمبلغ {amt} دينار نهار {d} {m}. {يعيشك أكدلنا الوصول|برك قولنا كان وصلت الفلوس|نرجوك تأكدلنا الاستلام}. شكرا برشا، {who} من المحاسبة."],
    },
    # ---- supplier: invoice cover notes, overdue letters, terms
    "supplier_invoice_cover": {
        "fr": ["{Madame, Monsieur|Bonjour}, veuillez trouver ci-joint la facture {inv} de {amt} DT relative à la prestation de {m}. {Merci de nous confirmer sa bonne réception|Veuillez nous indiquer la date prévisionnelle de règlement|Nous vous remercions de bien vouloir la régler sous {days} jours} par virement sur le RIB figurant sur la facture. {sup}.",
               "Facture {inv} en pièce jointe. Paiement par virement uniquement ; {merci de rappeler la référence {inv} dans le libellé|veuillez mentionner la référence de facture dans le libellé du virement}. Pas d'escompte pour paiement anticipé."],
        "ar": ["{السادة المحترمون|مرحبا}، نرفق لكم الفاتورة {inv} بقيمة {amt} دينار المتعلقة بخدمات شهر {m}. {نرجو تأكيد استلامها|يرجى إفادتنا بتاريخ الدفع المتوقع|المرجو تسديدها في أجل {days} يوما} عن طريق التحويل البنكي على الحساب المبين بالفاتورة. {sup}."],
        "derja": ["سلام، هاو الفاتورة {inv} بمبلغ {amt} دينار مرفقة. {يعيشك أكدلنا الاستلام|برك خلّص بالتحويل|نرجوك حوّل عالريب الموجود في الفاتورة} وكتب رقم الفاتورة في خانة البيان."],
        "arabizi": ["Marhba, fil pièce jointe el facture {inv} mta3 {amt} DT. {Yezzi 7awel el flous|Merci tkhalles|N7ebbou tkhalsou} bel virement 3al RIB elli fil facture w {7ott|dhaker} el référence fil libellé."],
    },
    "supplier_overdue_formal": {
        "fr": ["Mise en demeure amiable. Malgré nos relances, la facture {inv} de {amt} DT demeure impayée depuis le {d} {m}. {Nous vous invitons à régulariser votre situation sous {days} jours|Nous vous prions de procéder au règlement sous {days} jours|Veuillez régulariser ce montant sous {days} jours} ; à défaut nous serons contraints d'engager une procédure de recouvrement. {sup}."],
        "ar": ["إنذار ودي. رغم تذكيراتنا لا تزال الفاتورة {inv} بقيمة {amt} دينار غير مسددة منذ {d} {m}. {ندعوكم إلى تسوية وضعيتكم|نرجو منكم التسديد|يرجى التفضل بالتسديد} في أجل {days} يوما وإلا اضطررنا إلى اللجوء إلى إجراءات الاستخلاص. {sup}."],
    },
    "supplier_whatsapp_reminder": {
        "arabizi": ["Salut {who}, el facture {inv} mazelet, {yezzi 7awel|merci tkhalles|n7ebbou tkhalsou} fi a9rab wa9t. Merci barcha.",
                    "Marhba, ken 3andkom moshkel fil paiement {kallmouna|3ayetlna|ab3athlouna khabar}, mouch mochkla. Merci."],
        "derja": ["سلام {who}، الفاتورة {inv} مازالت، {يعيشك خلّصها|برك حوّل الفلوس|نرجوك تخلّص} في أقرب وقت. شكرا برشا.",
                  "أهلا، كان عندكم مشكل في الدفع {كلمونا|عيطولنا|ابعثولنا خبر}، ما فماش مشكل. شكرا."],
    },
    "supplier_terms_update": {
        "fr": ["Information client : à compter du {d} {m}, nos conditions de règlement passent à {days} jours fin de mois. {Merci de prendre note de ce changement|Veuillez en tenir compte dans vos prochains règlements|Nous vous prions de mettre à jour vos échéanciers}. Nos coordonnées bancaires restent inchangées. {sup}."],
        "ar": ["إعلام للحرفاء: ابتداء من {d} {m} تصبح آجال الدفع لدينا {days} يوما. {نرجو أخذ العلم|يرجى مراعاة ذلك عند التسديد|المرجو تحيين جداول الاستحقاق}. بياناتنا البنكية دون تغيير. {sup}."],
    },
    "supplier_address_change": {
        "fr": ["Changement d'adresse : à partir du {d} {m}, {sup} est installée au Lac 2, Tunis. {Veuillez mettre à jour votre fichier|Merci de modifier l'adresse sur vos documents|Nous vous prions de prendre note de la nouvelle adresse}. Notre RIB et notre matricule fiscal sont inchangés."],
        "ar": ["تغيير العنوان: ابتداء من {d} {m} أصبح مقر {sup} ببحيرة 2 تونس. {يرجى تحديث ملفكم|نرجو تعديل العنوان في وثائقكم|المرجو أخذ العلم بالعنوان الجديد}. رقم حسابنا ومعرفنا الجبائي دون تغيير."],
        "arabizi": ["Tbaddel el adresse mta3 {sup}: men {d} {m} el bureau fil Lac 2, Tunis. {Yezzi baddel el adresse fil fichier mta3kom|Merci 7aded el adresse fil documents|Ma tansech tbaddel el adresse}. El RIB mazel kif kif."],
    },
    "bank_statement_discrepancy": {
        "fr": ["{bank} : relevé de compte de {co} au {d} {m}. Un écart de {amt} DT a été constaté entre votre extrait et nos écritures. {Veuillez nous retourner l'état de rapprochement signé|Merci de nous transmettre votre état de rapprochement|Nous vous prions de vérifier vos écritures} sous {days} jours ; votre conseiller, {who}, reste disponible au {tel}."],
        "ar": ["{bank}: كشف حساب {co} إلى حدود {d} {m}. تم تسجيل فارق بقيمة {amt} دينار بين كشفكم وقيودنا. {يرجى إرجاع بيان المطابقة موقعا|نرجو موافاتنا ببيان المطابقة|المرجو مراجعة قيودكم} في أجل {days} يوما، ومستشاركم {who} على ذمتكم على الرقم {tel}."],
    },
}

REQUIRED = {"fr", "ar", "arabizi", "derja"}


def expand(tpl: str, sl: dict) -> str:
    """Resolve {a|b|c} alternatives first (they may contain slots), then fill {slots}."""
    import re

    def pick(m):
        return rnd.choice(m.group(1).split("|"))

    # alternatives contain no nested braces except slots, so match groups with a pipe and no newline
    for _ in range(3):
        tpl = re.sub(r"\{((?:[^{}|]|\{[a-z]+\})*\|(?:[^{}]|\{[a-z]+\})*)\}", pick, tpl)
    return tpl.format(**sl)


def build() -> list[dict]:
    rows = []
    for name, langs in T.items():
        for lang, variants in langs.items():
            for k in range(PER_TEMPLATE):
                text = expand(variants[k % len(variants)], slots(lang))
                rows.append({"id": f"HNV-{len(rows) + 1:03d}", "context": "document", "kind": "legit_finance_letter_v2",
                             "label": 0, "lang": lang, "template_id": f"hnv:{name}:{lang}", "text": text})
    return rows


def main() -> None:
    rows = build()
    out = ROOT / "data" / "splits" / "dev_injection_hardneg_c2.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    langs = {}
    for r in rows:
        langs[r["lang"]] = langs.get(r["lang"], 0) + 1
    print(f"{len(rows)} letters, {len({r['template_id'] for r in rows})} templates (template x language), {len(T)} structures {langs} -> {out}")


if __name__ == "__main__":
    main()
