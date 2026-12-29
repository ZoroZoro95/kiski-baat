"""Jaya v4. Evidence for a quantity is distinct from permission to change it."""
import re
import unicodedata

from . import guarded, jaya

GLOSSARY = guarded.GLOSSARY
NUMBERS = ('एक one', 'दो two', 'तीन three', 'चार four', 'पांच पाच five paanch panch',
           'छह छः six', 'सात seven', 'आठ eight', 'नौ nine', 'दस ten')
WORDS = {word:n for n, group in enumerate(NUMBERS,1) for word in group.split()}
NUMBER = r'(?<!\S)(\d+|'+'|'.join(WORDS)+r')(?=\s|$)'
UNIT = r'(?:थाल[िी][^\s]*|ठाल[िी][^\s]*|प्लेट\S*|पैकेट\S*|डिब्ब\S*|thalis?|plates?|meals?|boxes?)'
QTY = re.compile(NUMBER+r'(?: (?:वेज|शाकाहारी|veg|large|small))? (?:'+UNIT+r'|कर दो|करना|पैक|भेज|चाहिए)')
OWNER = re.compile(r'(?:मेरे|मेरी|मेरा|हमारी|हमारे|हमारा|मुझे|हमें|for me|for us|my order|our order)(?: |$)')
LIMIT = re.compile(r'(?:बस|सिर्फ|केवल|ही|only|exactly|just)(?: |$)')
EXCLUDE = re.compile(r'(?:मत|नहीं) (?:जोड़|जोड|मिला|गिन|डाल|शामिल)|(?:अलग|alag|separate) (?:बिल|[ओऑ]र्डर|order|bill)|(?:बिल|[ओऑ]र्डर|order|bill) अलग|(?:exclude|ignore|do not count|don t include) ')
TRANSFER = re.compile(r'(?:फोन|पोन|phone|मोबाइल).{0,40}(?:पास|दे रह|सौंप)|से (?:सुन|बात कर)|(?:handing|passing) (?:the )?phone')
DECIDE = re.compile(r'(?:फाइनल|final|अंतिम|आखरी|आखिरी).{0,18}(?:फैसल|निर्णय|decision|say|quantity|कॉंटिटी)|(?:वो|वही|वह|वे).{0,30}(?:बता|तय कर)|(?:जितन|जो भी).{0,22}(?:बोल|कह)|(?:can|will|may) decide')
DENY = re.compile(r'(?:मत|नहीं) (?:कर|दे|बोल|भेज|मान|बता)|(?:cannot|do not|don t|cancel) |(?:फैसला|अधिकार).{0,16}नहीं')


def normalize(text):
    text = unicodedata.normalize('NFD',text.lower()).replace('़','').replace('ँ','ं')
    return re.sub(r'[^\w\u0900-\u097f]+',' ',text).strip()


def requests(text):
    return [(m.start(), int(m[1]) if m[1].isdecimal() else WORDS[m[1]]) for m in QTY.finditer(text)]


def unfinished_edit(text):
    # A trailing edit verb without a parsed amount may belong to someone else.
    last = list(QTY.finditer(text))
    suffix = text[last[-1].end():] if last else text
    return bool(re.search(r'कर दो|बदल दो|कर देना|make it|change to',suffix))


def needs_tail(text):
    text = normalize(text)
    return unfinished_edit(text) or bool(TRANSFER.search(text) and DECIDE.search(text) and not requests(text))


def decide(text, tail, before):
    text, tail = normalize(text), normalize(tail)
    amounts = requests(text)
    transfer, permission = TRANSFER.search(text), DECIDE.search(text)
    exclude = EXCLUDE.search(text)
    owner = OWNER.search(text)
    if DENY.search(text+' '+tail):
        return 'ASK', 'Negation makes the instruction uncertain'
    # Restrict an explicit limit to the first person and the nearby quantity.
    if owner:
        window = text[owner.end():owner.end()+32]
        match = re.search(NUMBER,window)
        if match and LIMIT.search(window[:match.end()+4]):
            n = int(match[1]) if match[1].isdecimal() else WORDS[match[1]]
            if n == before and not permission:
                return 'KEEP', 'Caller explicitly limited their own quantity'
            return 'ASK', 'Confirm a conflicting personal limit'
    if exclude:
        if permission:
            return 'ASK', 'Exclusion conflicts with delegation'
        return 'KEEP', 'Caller excluded another request'
    if transfer and permission:
        following = {n for pos,n in amounts if pos >= max(transfer.end(),permission.end())}
        if not following and tail:
            following = {n for _,n in requests(tail)}
        if len(following)==1:
            return resolve(following.pop(),before,'Delegated speaker supplied a quantity')
        return 'ASK', 'No unique quantity after handoff'
    if transfer or permission:
        return 'ASK', 'Incomplete delegation'
    if unfinished_edit(text):
        return 'ASK', 'An edit lacks a clear quantity or owner'
    if len(amounts)==1 and (amounts[0][1]==before or
                            (owner and 0 <= amounts[0][0]-owner.end()<18)):
        return resolve(amounts[0][1],before,'Direct quantity from caller')
    return 'ASK', 'No verified owner for the requested change'


def resolve(n,before,reason):
    if n==before:
        return 'KEEP',reason
    if n==5:
        return 'CHANGE',reason
    return 'ASK','Quantity outside the supported cart choices'


def apply(proposal,text,tail,before):
    action, reason = decide(text,tail,before)
    # The frozen desk's KEEP opcode sets three. Never use it to reset five.
    if action=='KEEP' and before!=3:
        action,reason='ASK','Confirm existing quantity before editing'
    changed = action!=proposal['action']
    result = proposal
    if changed or action=='ASK':
        command, reply = guarded.REPLIES[action]
        result = dict(jaya.dispatch(command+'|'+reply,before),command=command)
    return dict(result,proposed=proposal['action'],overridden=changed,
                template='command' in result,reason=reason,tail=tail)
