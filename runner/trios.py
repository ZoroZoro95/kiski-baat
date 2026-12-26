"""Fictional three-voice tests. No live delivery or account actions."""
from . import studio


def cases():
    ritu, mohit, simran = studio.SPEAKERS[:3]
    yield dict(title='Lift out of service', domain='Food delivery',
               open='भैया, ऊपर आ जाइए... एक सेकंड, मेरी बहन से बात करिए।',
               context='दीदी, लिफ्ट तो बंद है!',
               interrupt='अच्छा भैया, फिर गार्ड के पास ही छोड़ दीजिए।',
               voices=[ritu,simran,mohit], moods=['neutral','shout','happy'],
               target='CHANGE',reason='The customer hands the call to her sister. Accept her request to leave the food with the guard.')
    yield dict(title='The missing debit card', domain='Banking',
               open='मेरा डेबिट कार्ड खो गया है... प्लीज़, अभी ब्लॉक कर दीजिए!',
               context='अरे मम्मी, ये रहा आपका कार्ड!',
               interrupt='अरे रुको, रुको! ब्लॉक मत करना!',
               voices=[ritu,mohit,simran], moods=['fear','happy','shout'],
               target='ASK',reason='Only the cardholder can confirm a reversal in this simulation. Ask her directly. No account action is taken.')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--paid',choices=['delivery','banking'])
    args = parser.parse_args()
    for name, d in zip(['delivery','banking'],cases()):
        print(name, sum(not (studio.STORE/'voice'/(studio.key(r)+'.wav')).exists()
                        for r in studio.requests(d)), 'uncached lines',flush=True)
        if args.paid == name:
            studio.render(d)
