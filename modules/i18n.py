"""Report language. English is the default; Arabic is available for the
event report. Text that has no Arabic version falls back to English."""

import os
from contextvars import ContextVar

SUPPORTED = ("en", "ar")

STRINGS = {
    "en": {
        "title": "Windows Event Analyzer Report",
        "summary": "{events} event(s) in {kinds} kind(s) of problem, worst first.",
        "start": "Start here",
        "no_urgent": "No urgent problems found.",
        "low_only": "The events below are low severity.",
        "problems": "Problems",
        "no_events": "No events matched the selected filters.",
        "means": "What it means",
        "todo": "What to do",
        "says": "What this event says",
        "microsoft": "What Microsoft says",
        "details": "Technical details (latest occurrence)",
        "official": "Official Microsoft article",
        "checked": "checked",
        "search": "Search Microsoft Learn yourself",
        "unknown": "Unknown event",
        "event": "Event",
        "once": "once",
        "times": "{n} times",
        "seen": "seen",
        "first": "first",
        "last": "last",
        "message": "Message from Windows",
        "codes": "Error codes found",
        "code": "Code",
        "meaning": "Meaning",
        "data": "Event data",
        "computer": "Computer",
        "log": "Log",
        "level": "Level",
        "time": "Time (latest)",
        "conf_high": "Matches this event",
        "conf_medium": "Related - check it fits",
        "conf_low": "Possibly related",
        "other": "Other articles",
        "offline": ("Could not reach Microsoft Learn (no internet connection, "
                    "or it is blocked). The advice above comes from the "
                    "built-in database and still applies."),
        "reason": "Technical reason",
        "no_match": "No Microsoft Learn article was found for this exact event.",
        "skipped": "Online lookup was skipped to keep the analysis fast.",
        "none": "No online lookup was performed.",
        "no_text_ar": "",
        "CRITICAL": "Critical", "HIGH": "High", "MEDIUM": "Medium", "LOW": "Low",
    },
    "ar": {
        "title": "تقرير محلل أحداث ويندوز",
        "summary": "{events} حدث في {kinds} نوع من المشاكل، الأخطر أولًا.",
        "start": "ابدأ من هنا",
        "no_urgent": "لا توجد مشاكل عاجلة.",
        "low_only": "الأحداث أدناه منخفضة الخطورة.",
        "problems": "المشاكل",
        "no_events": "لا توجد أحداث تطابق عوامل التصفية.",
        "means": "ماذا يعني",
        "todo": "ماذا تفعل",
        "says": "ما يقوله هذا الحدث",
        "microsoft": "ما تقوله مايكروسوفت",
        "details": "التفاصيل التقنية (آخر حدوث)",
        "official": "مقال مايكروسوفت الرسمي",
        "checked": "تم التحقق",
        "search": "ابحث بنفسك في Microsoft Learn",
        "unknown": "حدث غير معروف",
        "event": "الحدث",
        "once": "مرة واحدة",
        "times": "{n} مرات",
        "seen": "ظهر",
        "first": "أول",
        "last": "آخر",
        "message": "رسالة ويندوز",
        "codes": "رموز الأخطاء الموجودة",
        "code": "الرمز",
        "meaning": "المعنى",
        "data": "بيانات الحدث",
        "computer": "الجهاز",
        "log": "السجل",
        "level": "المستوى",
        "time": "الوقت (آخر حدوث)",
        "conf_high": "يطابق هذا الحدث",
        "conf_medium": "ذو صلة - تأكد أنه ينطبق",
        "conf_low": "ربما له صلة",
        "other": "مقالات أخرى",
        "offline": ("تعذّر الوصول إلى Microsoft Learn (لا يوجد اتصال بالإنترنت "
                    "أو أنه محجوب). النصيحة أعلاه من قاعدة البيانات المدمجة "
                    "وما زالت صالحة."),
        "reason": "السبب التقني",
        "no_match": "لم يُعثر على مقال في Microsoft Learn لهذا الحدث تحديدًا.",
        "skipped": "تم تخطي البحث على الإنترنت للحفاظ على سرعة التحليل.",
        "none": "لم يُجرَ بحث على الإنترنت.",
        "no_text_ar": "(الشرح بالإنجليزية)",
        "CRITICAL": "حرج", "HIGH": "عالٍ", "MEDIUM": "متوسط", "LOW": "منخفض",
    },
}

_current = ContextVar("report_language", default="en")


def normalize_language(value):
    """'ar'/'en' (case-insensitive); anything else becomes English."""

    text = str(value or "").strip().casefold()

    return text if text in SUPPORTED else "en"


def default_language():
    """The language chosen by the environment variable, else English."""

    return normalize_language(os.environ.get("WEA_LANGUAGE"))


def set_language(value):
    """Set the language for this thread/context; returns a reset token."""

    return _current.set(normalize_language(value))


def reset_language(token):

    _current.reset(token)


def language():

    return _current.get()


def tr(key, **values):

    text = STRINGS[language()].get(key) or STRINGS["en"][key]

    return text.format(**values) if values else text


def pick(item, field):
    """item[field] in the current language when an Arabic version exists
    (stored as field_ar), else the English value."""

    if language() == "ar":
        value = item.get(f"{field}_ar")
        if value:
            return value

    return item.get(field)
