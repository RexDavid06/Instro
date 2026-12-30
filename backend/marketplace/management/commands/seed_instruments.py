from django.core.management.base import BaseCommand
from django.utils.text import slugify
from marketplace.models import Instrument
NAMES=['Drums','Piano','Keyboard','Lead Guitar','Rhythm Guitar','Bass Guitar','Acoustic Guitar','Saxophone','Trumpet','Trombone','Violin','Viola','Cello','Flute','Clarinet','Percussion','Conga','Talking Drum','Harmonica','Organ']
class Command(BaseCommand):
    help='Create the initial instrumental categories.'
    def handle(self,*args,**kwargs):
        for name in NAMES: Instrument.objects.get_or_create(slug=slugify(name),defaults={'name':name})
        self.stdout.write(self.style.SUCCESS(f'Instrument catalog ready ({len(NAMES)} categories).'))
