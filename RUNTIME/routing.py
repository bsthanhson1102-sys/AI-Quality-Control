"""Conservative offline routing; ambiguous requests require explicit triggers."""
import re
import unicodedata

ALIASES = {'programming': ('python','javascript','lập trình','code','mã nguồn'), 'automation': ('tự động hóa','automation'), 'architecture': ('kiến trúc','runtime'), 'writing': ('viết bài','caption','content'), 'seo': ('seo',), 'image-editing': ('chỉnh ảnh',), 'image-generation': ('tạo ảnh',), 'video': ('video',), 'study': ('ôn tập','học tập'), 'research': ('nghiên cứu','research'), 'medical-fact-verification': ('y khoa','lâm sàng'), 'explicit-ai-qc-audit': ('kiểm định ai-qc','audit ai-qc')}

def route(brief, entries, explicit=None):
    normalized=unicodedata.normalize('NFC',brief).casefold()
    triggers=set(explicit or [key for key, words in ALIASES.items() if any(re.search(r'(?<!\w)'+re.escape(w)+r'(?!\w)',normalized) for w in words)])
    matches=[s for s in entries if s['status']=='active' and triggers.intersection(s['triggers'])]
    primary=[s for s in matches if s['id']!='ai-qc-router'] or matches
    if len(primary)!=1:
        raise ValueError('ambiguous or missing primary skill; explicit trigger required')
    level='FULL' if any(w in normalized for w in ('y khoa','lâm sàng','production','runtime','bảo mật','audit')) or len(matches)>1 else 'STANDARD'
    return primary[0],level
