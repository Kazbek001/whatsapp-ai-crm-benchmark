"""Legacy Python port and weighted multilingual rules for short messages."""

import re
import unicodedata

from .crm import extract_case_ref
from .types import Prediction


class LegacyRules:
    """Port of Main.classifyIntent from the Java baseline. First matching rule wins."""

    _RULES = (
        ("pricing", ("price", "cost", "pricing")),
        ("business_hours", ("hour", "open", "opening")),
        ("sales", ("sales", "manager", "contact")),
        ("information", ("information", "details")),
        ("support", ("help", "hello", "support", "service")),
    )

    def classify(self, text: str) -> Prediction:
        if not isinstance(text, str):
            raise TypeError("message must be a string")
        lowered = text.lower()
        for intent, words in self._RULES:
            if any(word in lowered for word in words):
                return Prediction(intent)
        return Prediction("fallback")  # v1 has no case-reference extractor


def _rules(*pairs):
    """Build [(compiled_regex, weight)] from (weight, pattern) pairs."""
    return [(re.compile(pattern), weight) for weight, pattern in pairs]


# Match each feature once. A concrete failure outranks most topic hints.
_PATTERNS = {
    "support": _rules(
        # Account recovery is an action even without an explicit failure word.
        (
            5,
            r"\b(reset|restore|recover|forgot|lost|unlock)\b(?: \w+){0,3} (password|passcode|access|account|login)\b",
        ),
        (
            5,
            r"\b(восстанов\w*|сброс\w*|забыл\w*|верну\w*|разблокир\w*)(?: \w+){0,2} (доступ\w*|парол\w*|аккаунт\w*)\b",
        ),
        (
            5,
            r"\b(құпия ?сөз\w*|кіру\w*|қолжетімділік\w*)(?: \w+){0,3} (ұмыт\w*|қалпына|ауыстыр\w*|жаңарт\w*)\b",
        ),
        (5, r"\b(not working|doesn't work|isn't working|won't (load|open|work)|stopped \w+ing)\b"),
        (5, r"\b(can't|cannot|unable to) (log ?in|sign ?in|access|connect|open|pay|reset|load)\b"),
        (4, r"\b(errors?|bug|broken|crash\w*|freez\w*|glitch\w*|fail\w*|declin\w*|reject\w*|stuck)\b"),
        (4, r"\b(never (got|receiv\w*|arriv\w*|delivered)|disappear\w*|(charged|billed) twice)\b"),
        (3, r"\b(refund|ticket|my case|existing case|complaint|problem|issue|support)\b"),
        (1, r"\b(help|hello|hi|hey)\b"),
        (5, r"\b(ошибк|сбой|вылета|зависа|слома|пропал|списал|отклонен)\w*"),
        (5, r"\bне (работа|открыва|загружа|могу|получается|проход|прош|приш|приход)\w*"),
        (
            3,
            r"\b(возврат|вернуть деньги|обращени|заявк|тикет|проблем|техподдержк|поддержк|помогите|помощь)\w*",
        ),
        (1, r"\b(здравствуйте|привет)\b"),
        (5, r"\b(қате|істемей|ашылмай|жүктелмей|қатып|құлап|ақау|кіре алмай|өтпеді|өтпей|келмей)\w*"),
        (3, r"\b(қайтарым|қайтару|өтіні|мәселе|көмек|қолдау)\w*"),
        (1, r"\bсәлем\w*"),
    ),
    "pricing": _rules(
        (3, r"\b(bill (me|us)|surcharges?|доплат\w*|наценк\w*|төлем мөлшері)\b"),
        (
            3,
            r"\b(prices?|pricing|costs?|fees?|charges?|quotes?|quotations?|discounts?|tariffs?|rates?|cheaper|paid|free|estimate)\b",
        ),
        (3, r"\bhow much\b(?! (time|space|storage))"),
        (1, r"\b(pay|paying|payments?|subscription|plans?|per (user|month|seat)|monthly|annual)\b"),
        (
            3,
            r"\b(цен[аыуеой]|стоимост\w*|стоит(ь)?|стоят|тариф\w*|скидк\w*|расценк\w*|прайс\w*|коммерческ\w* предложен\w*)\b",
        ),
        (1, r"\b(подписк|оплат|платить|платеж|в месяц|ежемесячн|бесплатн)\w*"),
        (3, r"\b(баға|қанша тұр|құны|жеңілдік|ақысы|теңге)\w*"),
        (1, r"\b(төле|тегін|айына|ай сайын)\w*"),
    ),
    "business_hours": _rules(
        (
            3,
            r"\b(when can (?:\w+ ){0,3}(reach|visit|call)|приемн\w* (дни|часы)|қай уақытта|қабылдау уақыты)\b",
        ),
        (
            3,
            r"\b(hours|opening|closing|closes?|closed|opens?)\b(?! (?:an? |the |my )?(account|ticket|case|file|app|page|link)\b)",
        ),
        (
            3,
            r"\b(what time|until when|when (are you|can (i|we) (call|reach|visit)|do you|does (your|the) (team|office)|will you)|lunch break)\b",
        ),
        (
            1,
            r"\b(schedule|weekends?|(?:mon|tues|wednes|thurs|fri|satur|sun)days?|holidays?|available|working days)\b",
        ),
        (
            3,
            r"\b(часы работы|график|режим работы|расписани|до скольки|во сколько|работаете|работает ли|дозвонит)\w*",
        ),
        (3, r"\b(открыты|закрыты|закрыва|открыва|круглосуточн|в какое время)\w*"),
        (1, r"\b(выходн|суббот|воскресень|праздник)\w*"),
        (
            3,
            r"\b(жұмыс уақыт|жұмыс кесте|жұмыс істейсі|ашық|ашыла|жабыла|қашанға дейін|нешеде|нешеге|кесте)\w*",
        ),
        (1, r"\b(демалыс|сенбі|жексенбі|мереке|тәулік)\w*"),
    ),
    "sales": _rules(
        (3, r"\b(get in touch|become a customer|стать (вашим )?клиент\w*|келісімшарт\w*)\b"),
        (
            3,
            r"\b(sales|resellers?|partnerships?|contracts?|commercial team|procurement|representative)\b",
        ),
        (3, r"\b(demo|demonstration|trial|buy|buying|purchas\w*|orders?|subscribe|sign up)\b"),
        (2, r"\b(manager|contact|call me|speak to|talk to|in touch|put me through|book a call)\b"),
        (
            3,
            r"\b(отдел\w* продаж|по продажам|демо|демонстрац\w*|пробн\w*|купить|покупк\w*|заказать|заказ|оформить|договор\w*|партнерств\w*|сотрудничеств\w*|закуп\w*)\b",
        ),
        (2, r"\b(менеджер|связаться|свяжитесь|позвонит|представител|подключить)\w*"),
        (3, r"\b(сату бөлім|сатып ал|тапсырыс|жазылғым|қосылғым|көрсетіп бер)\w*"),
        (2, r"\b(байланыс|хабарлас|қоңырау|өкіл)\w*"),
    ),
    "information": _rules(
        # Company policies and retention practices.
        (
            4,
            r"\b((data|record|message) (retention|storage|protection)|privacy polic\w*|how long (do you |are )?(store|keep|retain))\b",
        ),
        (
            4,
            r"\b(политик\w* конфиденциальности|хран\w*(?: \w+){0,2} (данн\w*|переписк\w*|сообщени\w*)|сведени\w*)\b",
        ),
        (4, r"\b(құпиялылық|дерек\w*(?: \w+){0,3} сақта\w*)\b"),
        (4, r"\b(does|do|can|will) (it|this|the \w+|your \w+) (support|work|integrate|connect|run)\b"),
        (
            3,
            r"\b(information|info|details?|features?|requirements?|integrat\w*|compatib\w*|capabilities|specifications?)\b",
        ),
        (
            2,
            r"\b(formats?|attachments?|languages?|limits?|export|import|workspaces?|platforms?|devices?|android|ios|interface|documentation)\b",
        ),
        (2, r"\b(office|location|address|about (your|the) (product|company|service))\b"),
        (
            3,
            r"\b(подробн|информац|возможност|требован|документ|интеграци|совместим|поддерживает|характеристик|выгруз|экспорт|доступен|регистрац)\w*",
        ),
        (
            2,
            r"\b(что такое|что умеет|о компании|о продукте|как работает|офис|адрес|филиал|приложени)\w*",
        ),
        (
            3,
            r"\b(ақпарат|мәлімет|толығырақ|мүмкіндік|талап|құжат|интеграция|үйлесімді|қолдайды|қолжетімді|тіркел|тілдер|формат)\w*",
        ),
        (2, r"\b(өнім|компания|бағдарлама)\w* туралы\b"),
    ),
}

_PRIORITY = ("support", "pricing", "business_hours", "sales", "information")
# Suppress explicit topic denials locally. Preserve failure phrases like "not working".
_DECLINED_CONTACT = re.compile(
    r"\b(?:(?:do not|don't|never) (?:contact|call|reach|phone|connect|transfer)"
    r"(?: me| us)?(?: (?:to |with )?(?:the )?(?:sales|support|a manager)(?: team)?)?"
    r"|не (?:связывайтесь|соединяйте|звоните|звонить)(?: меня| мне)?"
    r"(?: с (?:отделом продаж|менеджером|поддержкой))?"
    r"|(?:сату бөлімі\w*|менеджер\w*|қолдау\w*) (?:хабарласпа\w*|керек емес))\b"
)
_DENIAL = re.compile(
    r"\b(?:(?:no|not|not about|don't want|don't need|do not want|do not need|не|не нужен|не нужна|не хочу|не про)"
    r" (?:a |the |any )?(?:sales|demo|support|pricing|prices?|help|problem|issue|"
    r"демо|продаж\w*|поддержк\w*|цен\w*|помощь|ошибк\w*)"
    r"(?: or (?:support|sales|demo))?|"
    r"(?:демо|сату|қолдау|көмек|баға) (?:қажет емес|керек емес|емес))\b"
)


def normalize(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError("message must be a string")
    text = unicodedata.normalize("NFKC", text).casefold().replace("ё", "е").replace("’", "'")
    cleaned = re.sub(r"[^\w']+", " ", text.replace("ʼ", "'")).strip()
    return " ".join(_DENIAL.sub(" ", _DECLINED_CONTACT.sub(" ", cleaned)).split())


class MultilingualRules:
    """Each matching feature contributes once. Ties follow the declared priority."""

    def evidence(self, text: str) -> dict[str, list[tuple[str, int]]]:
        """Return the first matched span and weight for each firing feature."""
        normalized = normalize(text)
        evidence = {
            intent: [(m.group(), w) for pattern, w in patterns if (m := pattern.search(normalized))]
            for intent, patterns in _PATTERNS.items()
        }
        if ref := extract_case_ref(text):
            evidence["support"].append((ref, 5))
        return evidence

    def scores(self, text: str) -> dict[str, int]:
        return {label: sum(w for _, w in hits) for label, hits in self.evidence(text).items()}

    def classify(self, text: str) -> Prediction:
        scores = self.scores(text)
        best = max(_PRIORITY, key=scores.get)
        return Prediction(best if scores[best] else "fallback", extract_case_ref(text))
