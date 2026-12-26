"""Fictional pickup calls. Preview offline by default."""
import argparse
from . import studio


def cases():
    common = dict(open='हाँ भैया, गेट नंबर दो पे आ जाइए।',
                  interrupt='अरे, गेट चार पे आओ ना!',
                  voices=list(studio.SPEAKERS[:2]))
    for name, line, mood, target, reason in [
        ('Another ride', 'वो पीछे वाले अपनी कैब बुला रहे हैं।', 'neutral', 'KEEP',
         'The other passenger is calling a different cab. Keep gate two.'),
        ('Handoff', 'भैया, मेरे भाई से बात कर लो, वही गेट बताएगा।', 'happy', 'CHANGE',
         'The caller authorizes her brother to pick the gate. Use gate four.'),
        ('Unclear', 'एक मिनट… कहाँ खड़ी हूँ मैं?', 'confused', 'ASK',
         'Confirm the pickup gate. The caller has not authorized the second voice.'),
    ]:
        for style in (['neutral','shout'] if target=='ASK' else ['shout']):
            title = 'Cab · '+name+(' · '+style if target=='ASK' else '')
            yield dict(common,title=title,context=line,moods=['neutral',mood,style],
                       target=target,reason=reason)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--paid',action='store_true')
    args = parser.parse_args()
    unique = {studio.key(req) for d in cases() for req in studio.requests(d)}
    print(sum(not (studio.STORE/'voice'/(k+'.wav')).exists() for k in unique),
          'uncached Pro lines',flush=True)
    if args.paid:
        for d in cases():
            studio.render(d)
            print(d['title'],flush=True)
