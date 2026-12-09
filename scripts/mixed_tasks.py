"""Deterministic Italian writing and Python tasks with bounded, static answer checks."""
import ast
import random
import re


def italian_note(rng, index):
    town = rng.choice(('Rocca Alta', 'Borgolago', 'Pietragrigia', 'Valle Chiara'))
    subject = rng.choice(('La biblioteca', 'Il gruppo teatrale', 'La squadra di sala', 'Il circolo di lettura'))
    action = rng.choice(('ha chiesto una prova con il pubblico', 'ha aggiornato il calendario',
                         'ha prenotato uno spazio accessibile', 'ha raccolto i commenti dei volontari'))
    return f'Appunto {index} da {town}. {subject} {action} per la prossima stagione.'


def mixed(target, seed, repeat):
    rng = random.Random(seed)
    nonce = f'{rng.getrandbits(64):016x}'
    if repeat == 0:
        seats, booked, cancelled = rng.randrange(120, 171), rng.randrange(65, 92), rng.randrange(3, 10)
        details = (f'La sala Aurora mette in vendita {seats} posti. Le prenotazioni registrate sono {booked}.',
                   f'Aggiornamento per Aurora: {cancelled} delle prenotazioni sono state annullate. Non ci sono altri movimenti.')
        task = ('Scrivi in italiano una nota al responsabile della biglietteria. Apri con PRENOTATI=<numero> e '
                'LIBERI=<numero> dopo gli annullamenti. Poi spiega il calcolo e proponi come comunicare i posti disponibili.')
        facts = {'PRENOTATI': booked-cancelled, 'LIBERI': seats-booked+cancelled}
    elif repeat == 1:
        start, first, pause, second = rng.randrange(8, 15), rng.randrange(25, 45), 10, rng.randrange(20, 40)
        end = start*60 + first + pause + second
        details = (f'Il seminario del mattino al centro Iris inizia alle {start:02}:00. La prima lezione dura {first} minuti.',
                   f'Al centro Iris sono previsti {pause} minuti di pausa fra le due lezioni. La seconda dura {second} minuti.')
        task = ('Redigi in italiano un messaggio per i partecipanti al seminario Iris. Apri con FINE=HH:MM e '
                'LEZIONE=<minuti totali di lezione, pausa esclusa>. Poi descrivi il programma con orari e istruzioni di accoglienza.')
        facts = {'FINE': f'{end//60:02}:{end%60:02}', 'LEZIONE': first+second}
    elif repeat == 2:
        a, b, d = rng.randrange(5, 14), rng.randrange(15, 25), rng.randrange(2, 5)
        events = [('iris', a), ('olmo', b), ('iris', -d), ('tiglio', 0), ('iris', 2)]
        details = (f'Esempio di ingresso Python: events = {events!r}.',
                   'Contratto: somma i valori per chiave, ometti i totali nulli e restituisci una lista di tuple ordinata per chiave.')
        task = ('Implementa totals(events) in Python per il contratto. Apri con un blocco ```python completo contenente '
                'la funzione, poi una singola assegnazione expected = [...] con il risultato letterale per l’esempio sopra. '
                'Dopo il blocco spiega l’algoritmo, i casi limite e il costo.')
        facts = [('iris',a-d+2),('olmo',b)]
    else:
        raise ValueError('mixed has exactly three tasks')
    if repeat == 2:
        modules = ('parser','report','archive','adapter')
        notes = [f'# Change {i} in {rng.choice(modules)}: {rng.choice(("normalize labels", "preserve signs", "group records", "validate input pairs"))}.'
                 for i in range(target//5)]
    else:
        notes = [italian_note(rng, i) for i in range(target//5)]

    def render(n):
        a, b = n//5, 3*n//5
        return '\n'.join([nonce,*notes[:a],details[0],*notes[a:b],details[1],*notes[b:n],task])

    def correct(output):
        if repeat==2:
            return python_answer(output, facts)
        normalized=output.replace('**','').replace('`','')
        # Check the first stated value, so a response listing several possible answers cannot pass.
        for name, value in facts.items():
            match=re.search(rf'\b{name}\s*[:=]\s*(\d+(?::\d\d)?)\b',normalized,re.I)
            if not match or match[1] != str(value):
                return False
        return True

    return render,len(notes),correct


def python_answer(output, expected):
    match=re.search(r'```(?:python|py)?[ \t]*\n(.*?)\n[ \t]*```',output,re.I|re.S)
    if not match:
        return False
    try:
        module=ast.parse(match[1])
    except (SyntaxError,ValueError,RecursionError):
        return False
    funcs=[node for node in module.body if isinstance(node,ast.FunctionDef) and node.name=='totals']
    values=[node.value for node in module.body if isinstance(node,ast.Assign) and len(node.targets)==1
            and isinstance(node.targets[0],ast.Name) and node.targets[0].id=='expected']
    # Compare syntax trees, without importing, evaluating or executing generated code.
    literal=ast.parse(repr(expected), mode='eval').body
    if len(funcs)!=1 or len(values)!=1 or len(funcs[0].args.args)!=1:
        return False
    body=list(ast.walk(funcs[0]))
    param=funcs[0].args.args[0].arg
    return (any(isinstance(n,ast.Name) and n.id==param for n in body)
            and any(isinstance(n,ast.Return) for n in body)
            and ast.dump(values[0])==ast.dump(literal))
