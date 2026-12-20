'''
Writes the list of the sentences of each language, voices/phrases/<lang>.txt, one a line :

    text said=file.wav

The voice packs are made from these lists. A line already there is kept (it may have been
corrected by hand) ; run again after a new sentence : only its line is added.

    python tools/voice_lists.py
'''

import gettext
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from include import cspeech    # pylint: disable=wrong-import-position

LANGUAGES = {'fr': 'fr_FR', 'en': 'en_GB', 'de': 'de_DE', 'es': 'es_ES', 'it': 'it_IT', 'nl': 'nl_NL'}
ORDER = ('fr', 'en', 'de', 'es', 'it', 'nl')

# The double and the triple of a number
SEGMENTS = {'fr': ('double', 'triple'), 'en': ('double', 'triple'), 'de': ('Doppel', 'Triple'),
            'es': ('doble', 'triple'), 'it': ('doppio', 'triplo'), 'nl': ('dubbel', 'triple')}

# The sounds of the game with a voice (sounds/<name>.ogg), said again by the modern voice, in the order of ORDER
RECORDED = {
    'SB': ('Dans le mille !', 'Bullseye!', 'Ins Schwarze!', '¡Diana!', 'Centro!', 'In de roos!'),
    'DB': ('Double bulle !', 'Double bullseye!', 'Doppel Bullseye!', '¡Doble diana!', 'Doppio centro!', 'Dubbele roos!'),
    'bullseye': ('Dans le mille !', 'Bullseye!', 'Ins Schwarze!', '¡Diana!', 'Centro!', 'In de roos!'),
    'doublebullseye': ('Double bulle !', 'Double bullseye!', 'Doppel Bullseye!', '¡Doble diana!', 'Doppio centro!', 'Dubbele roos!'),
    'double': ('Double !', 'Double!', 'Doppel!', '¡Doble!', 'Doppio!', 'Dubbel!'),
    'triple': ('Triple !', 'Triple!', 'Triple!', '¡Triple!', 'Triplo!', 'Triple!'),
    'open': ('Ouvert !', 'Open!', 'Offen!', '¡Abierto!', 'Aperto!', 'Open!'),
    'closed': ('Fermé !', 'Closed!', 'Geschlossen!', '¡Cerrado!', 'Chiuso!', 'Gesloten!'),
    'very_deep': ('Ça fait mal !', 'Very deep!', 'Das tut weh!', '¡Eso duele!', 'Che male!', 'Dat doet pijn!'),
    'toohigh': ('Trop haut !', 'Too high!', 'Zu hoch!', '¡Demasiado alto!', 'Troppo alto!', 'Te hoog!'),
    'target_toohigh': ('Trop haut !', 'Too high!', 'Zu hoch!', '¡Demasiado alto!', 'Troppo alto!', 'Te hoog!'),
    'punch-out_bull': ('K.O !', 'K.O!', 'K.O!', '¡K.O!', 'K.O!', 'K.O!'),
    'kapitalpressure': ('La pression monte !', 'Pressure, pressure!', 'Der Druck steigt!', '¡Sube la presión!', 'La pressione sale!', 'De druk loopt op!'),
    'kapitalhardcontrat': ('Alléluia !', 'Alleluia!', 'Halleluja!', '¡Aleluya!', 'Alleluia!', 'Halleluja!'),
    'target_hit': ('Oh oui !', 'Oh yeah!', 'Oh ja!', '¡Oh sí!', 'Oh sì!', 'O ja!'),
    'zapdamn': ('Oh oui !', 'Oh yeah!', 'Oh ja!', '¡Oh sí!', 'Oh sì!', 'O ja!'),
    'you': ("C'est toi !", "It's you!", 'Du bist es!', '¡Eres tú!', 'Sei tu!', 'Jij bent het!'),
    'newrecord': ("Tu l'as fait ! Nouveau record !", 'You did it! A new record!', 'Geschafft! Neuer Rekord!', '¡Lo lograste! ¡Nuevo récord!', "Ce l'hai fatta! Nuovo record!", 'Gelukt! Nieuw record!'),
    'newrecord2': ("Tu l'as fait ! Nouveau record !", 'You did it! A new record!', 'Geschafft! Neuer Rekord!', '¡Lo lograste! ¡Nuevo récord!', "Ce l'hai fatta! Nuovo record!", 'Gelukt! Nieuw record!'),
    'whatareyoudoing': ("Mais qu'est-ce que tu fais ?", 'What are you doing?', 'Was machst du denn?', '¿Pero qué haces?', 'Ma che fai?', 'Wat doe je nou?'),
    'pull': ('Pull !', 'Pull!', 'Pull!', '¡Pull!', 'Pull!', 'Pull!'),
    'bingo_win': ('Bingo !', 'Bingo!', 'Bingo!', '¡Bingo!', 'Bingo!', 'Bingo!'),
    'bingo_win1': ('Bingo !', 'Bingo!', 'Bingo!', '¡Bingo!', 'Bingo!', 'Bingo!'),
    'bingo_win2': ('Bingo !', 'Bingo!', 'Bingo!', '¡Bingo!', 'Bingo!', 'Bingo!'),
    'next_player': ('Joueur suivant', 'Next player', 'Nächster Spieler', 'Siguiente jugador', 'Prossimo giocatore', 'Volgende speler'),
    'winneris': ('Et le gagnant est...', 'And the winner is...', 'Und der Gewinner ist...', 'Y el ganador es...', 'E il vincitore è...', 'En de winnaar is...'),
    'winnerare': ('Et les gagnants sont...', 'And the winners are...', 'Und die Gewinner sind...', 'Y los ganadores son...', 'E i vincitori sono...', 'En de winnaars zijn...'),
    'yathzydarts_choix_combinaison': ('Choix de la combinaison', 'Choose your combination', 'Wähle deine Kombination', 'Elige la combinación', 'Scegli la combinazione', 'Kies je combinatie'),
    'risk_attack': ('Territoire attaqué', 'Territory attacked', 'Gebiet angegriffen', 'Territorio atacado', 'Territorio attaccato', 'Gebied aangevallen'),
    'risk_annexed': ('Territoire annexé', 'Territory annexed', 'Gebiet annektiert', 'Territorio anexionado', 'Territorio annesso', 'Gebied ingelijfd'),
    'risk_reinforcement': ('Renfort arrivé', 'Reinforcements have arrived', 'Verstärkung eingetroffen', 'Han llegado refuerzos', 'Rinforzi arrivati', 'Versterking gearriveerd'),
    'risk_miss': ('Tir manqué', 'Shot missed', 'Schuss daneben', 'Disparo fallado', 'Colpo mancato', 'Schot gemist'),
    'risk_allied_fire': ('Attention, tir allié', 'Watch out, friendly fire', 'Achtung, Eigenbeschuss', 'Cuidado, fuego amigo', 'Attenzione, fuoco amico', 'Pas op, eigen vuur'),
    'risk_enemy_destroyed': ('Territoire perdu', 'Territory lost', 'Gebiet verloren', 'Territorio perdido', 'Territorio perso', 'Gebied verloren'),
    'risk_friend_destroyed': ('Territoire perdu', 'Territory lost', 'Gebiet verloren', 'Territorio perdido', 'Territorio perso', 'Gebied verloren'),
    'beep1': ('Impossible de charger le son voulu', 'The sound could not be loaded', 'Der Ton konnte nicht geladen werden', 'No se ha podido cargar el sonido', 'Impossibile caricare il suono', 'Het geluid kon niet worden geladen'),
}


def game_texts(translate):
    '''
    Every sentence the games say without a name, as the games build it
    '''
    texts = [translate(key) for key in ('parade parfaite', 'out', 'Feaute')]
    # Duel : at most 180 points and the bonuses, halved
    for key in ('contre attaque de {n} points', 'subit {n} points de dommage'):
        texts += [translate(key).format(n=number) for number in range(1, 201)]
    # Tennis : the score of a game, then of a tie-break
    scores = (0, 15, 30, 40)
    texts += [f'{a} - {b}' for a in scores for b in scores]
    texts += [f'{a} A' for a in scores]
    texts += [f'{a} - {b}' for a in range(16) for b in range(16)]
    return texts


def sentences(lang):
    '''
    (title, [(text said, file)]) for each part of the list
    '''
    translate = gettext.translation('pydarts', os.path.join(ROOT, 'locales'), [LANGUAGES[lang]]).gettext
    double, triple = SEGMENTS[lang]
    segments = [(str(n), f'S{n}.wav') for n in range(1, 21)]
    segments += [(f'{double} {n}', f'D{n}.wav') for n in range(1, 21)]
    segments += [(f'{triple} {n}', f'T{n}.wav') for n in range(1, 21)]
    recorded = [(texts[ORDER.index(lang)], f'{name}.wav') for name, texts in RECORDED.items()]
    games = [(cspeech.spoken(text), cspeech.file_name(text)) for text in game_texts(translate)]
    return [('Segments', segments), ('Annonces (remplacent les sons du jeu)', recorded),
            ('Phrases des jeux', games)]


def main():
    folder = os.path.join(ROOT, 'voices', 'phrases')
    os.makedirs(folder, exist_ok=True)
    for lang in LANGUAGES:
        path = os.path.join(folder, f'{lang}.txt')
        kept = {}
        if os.path.isfile(path):
            with open(path, encoding='utf-8') as old:
                for line in old:
                    if '=' in line and not line.startswith('#'):
                        text, name = line.rstrip('\r\n').rsplit('=', 1)
                        kept[name] = text
        lines, seen = [], set()
        for title, pairs in sentences(lang):
            lines.append(f'# {title}')
            for text, name in pairs:
                if name not in seen:
                    seen.add(name)
                    lines.append(f'{kept.get(name, text)}={name}')
        with open(path, 'w', encoding='utf-8') as out:
            out.write('\n'.join(lines) + '\n')
        print(f'{lang} : {len(seen)} files')


if __name__ == '__main__':
    main()
