"""Demostración en vivo para la sustentación (unos 3 minutos): el mismo flujo multicast con la red tradicional y con SDN.

Un receptor suscrito (Rx-LAB2) y un observador que NO pidió el flujo (PC-LAB2), conectados al mismo conmutador. Con la
red tradicional, el observador recibe el flujo (inundación); con SDN, no recibe nada (poda). Con SDN muestra además el
recorrido completo que pidió el calificador 1: las suscripciones IGMP que aprendió el controlador (del receptor hacia el
núcleo), la regla que instaló en el conmutador de Laboratorio 2 y el descarte en un bloque sin receptores (Biblioteca).

Uso:  python3 gns3/multicast/demo_sustentacion.py
Si el servidor de GNS3 o los equipos de la emulación están apagados, los enciende antes de empezar (servidor con
gns3server --local y equipos con preparar_entorno.py, unos 3 a 5 minutos); conviene hacerlo antes de la sustentación.
No escribe en los datos publicados del proyecto: el registro del controlador queda en /tmp/demo_ryu.log.
Al final abre una gráfica para el público (/tmp/demo_resultado.png): los paquetes que recibió cada equipo con la red
tradicional y con el controlador, y el recorrido que programó el controlador. Sin ventana: --sin-grafica.
"""
import re
import subprocess
import sys
import time

from lib_experimento import GRUPO, SWITCHES, corrida, modo_autonomo, modo_sdn, sh, sh_bg

LOG = '/tmp/demo_ryu.log'
EQUIPOS = [('Rx-LAB2', 'receptor suscrito'), ('PC-LAB2', 'observador (no pidió el flujo)')]


def titulo(t):
    print('\n' + '=' * 72 + f'\n  {t}\n' + '=' * 72, flush=True)


def medir(arquitectura):
    for h, _ in EQUIPOS:
        sh(h, 'pkill tcpdump 2>/dev/null; rm -f /tmp/demo.pcap')
        sh_bg(h, f'tcpdump -i eth0 -s 96 -U -w /tmp/demo.pcap "udp and dst host {GRUPO}"')
    time.sleep(2)
    print(f'  El emisor envía 5 Mbit/s al grupo {GRUPO} durante 10 segundos...', flush=True)
    corrida('multicast', 1, duracion=10)
    for h, _ in EQUIPOS:
        sh(h, 'pkill -INT tcpdump')
    time.sleep(2)
    res = {}
    for h, _ in EQUIPOS:
        res[h] = int(sh(h, 'tcpdump -nr /tmp/demo.pcap 2>/dev/null | wc -l').strip() or 0)
    return res


def grafica(trad, sdn, puerto_rx, descartados, archivo='/tmp/demo_resultado.png'):
    """Gráfica para el público: barras por equipo y el recorrido que programó el controlador."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
    navy, gris, oro, rojo, azul = '#0C4F6D', '#8C969F', '#F2B01E', '#C8553D', '#1F7FB5'
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 15})
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6.5), gridspec_kw={'width_ratios': [1.15, 1]})
    fig.suptitle('Resultado de la demostración: el video llega solo a quien lo pidió', fontsize=20, fontweight='bold',
                 color=navy)
    xs, ancho = [0, 1], 0.36
    etiquetas = ['Receptor\n(lo pidió)', 'Observador\n(no lo pidió)']
    for k, (datos, nombre, color) in enumerate(((trad, 'Red actual', gris), (sdn, 'Con el controlador', navy))):
        vals = [datos['Rx-LAB2'], datos['PC-LAB2']]
        barras = a1.bar([x + (k - 0.5) * ancho for x in xs], vals, ancho, color=color, label=nombre)
        for b, v in zip(barras, vals):
            a1.text(b.get_x() + b.get_width() / 2, v + max(trad.values()) * 0.02, f'{v}', ha='center', va='bottom',
                    fontsize=16, fontweight='bold', color=color)
    a1.set_xticks(xs, etiquetas)
    a1.set_ylabel('Paquetes del video recibidos')
    a1.set_ylim(0, max(trad.values()) * 1.12)
    a1.legend(frameon=False, loc='upper center', bbox_to_anchor=(0.5, -0.16), ncol=2)
    for lado in ('top', 'right'):
        a1.spines[lado].set_visible(False)
    a1.set_title('Mismo bloque (Laboratorio 2), mismo video', fontsize=15, color='#333333')

    a2.set_xlim(0, 10)
    a2.set_ylim(0, 10)
    a2.axis('off')
    a2.set_title('Lo que hizo el controlador', fontsize=15, color='#333333')

    def caja(x, y, t, color, w=2.6, h=0.9, tc='white'):
        a2.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle='round,pad=0.02,rounding_size=0.15',
                                    fc=color, ec='none'))
        a2.text(x, y, t, ha='center', va='center', color=tc, fontsize=13, fontweight='bold')

    def flecha(x0, y0, x1, y1, color):
        a2.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle='-|>', mutation_scale=18, color=color, lw=2.5))

    caja(5, 9.1, 'Emisor del video', oro, w=3.4, tc='#1A1A1A')
    caja(5, 7.4, 'Núcleo', azul)
    caja(2.6, 5.6, 'LBA', azul)
    caja(7.6, 5.6, 'Biblioteca', gris)
    caja(2.6, 3.8, 'Laboratorio 2', azul)
    caja(1.4, 1.7, f'Receptor ✓\n{sdn["Rx-LAB2"]} paquetes', navy, w=2.7, h=1.3)
    caja(4.4, 1.7, f'Observador\n{sdn["PC-LAB2"]} paquetes', gris, w=2.7, h=1.3)
    flecha(5, 8.62, 5, 7.88, navy)
    flecha(4.6, 6.95, 3.0, 6.05, navy)
    flecha(5.4, 6.95, 7.2, 6.05, rojo)
    flecha(2.6, 5.12, 2.6, 4.28, navy)
    flecha(2.3, 3.33, 1.6, 2.4, navy)
    a2.text(7.6, 5.0, f'descartó {descartados}\npaquetes (nadie lo pidió)', ha='center', va='top', fontsize=12.5,
            color=rojo)
    a2.text(4.0, 2.95, f'regla: sale solo por el puerto {puerto_rx}', ha='left', va='center', fontsize=12.5,
            color=navy)
    fig.tight_layout(rect=(0, 0.02, 1, 0.93))
    fig.savefig(archivo, dpi=110)
    plt.close(fig)
    return archivo


def asegurar_entorno():
    """Enciende el servidor de GNS3 y los equipos de la emulación si están apagados."""
    import os
    import urllib.error
    import urllib.request

    def servidor_activo():
        try:
            urllib.request.urlopen('http://localhost:3080/v2/version', timeout=3)
            return True
        except urllib.error.HTTPError:
            return True                       # responde (pide autenticación): está encendido
        except (urllib.error.URLError, OSError):
            return False

    if not servidor_activo():
        print('Encendiendo el servidor de GNS3...', flush=True)
        subprocess.Popen(['gns3server', '--local'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        for _ in range(60):
            time.sleep(1)
            if servidor_activo():
                break
    encendidos = subprocess.run(['docker', 'ps', '--format', '{{.Names}}'], capture_output=True, text=True).stdout
    if 'GNS3.Emisor-MC.' not in encendidos or 'GNS3.Rx-LAB2.' not in encendidos:
        print('Los equipos de la emulación están apagados: encendiéndolos (unos 3 a 5 minutos)...', flush=True)
        preparar = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'preparar_entorno.py')
        subprocess.run([sys.executable, preparar], check=True, stdout=subprocess.DEVNULL)
        print('Emulación lista.', flush=True)


def main():
    asegurar_entorno()
    print('Preparando la red (calentamiento de 5 segundos)...', flush=True)
    modo_autonomo(snooping=False)
    corrida('multicast', 1, duracion=5)            # la primera corrida tras encender la emulación sale incompleta

    titulo('1. Red tradicional: los conmutadores deciden solos (el multicast se inunda)')
    trad = medir('tradicional')

    titulo('2. Red SDN: el controlador Ryu gestiona los grupos multicast')
    print('  Conectando los 13 conmutadores al controlador...', flush=True)
    modo_sdn(LOG)
    sdn = medir('sdn')
    reglas = sh('Switch-LAB2', f'ovs-ofctl -O OpenFlow13 dump-flows br0 | grep {GRUPO}')
    descarte = sh('Switch-Biblioteca', 'ovs-ofctl -O OpenFlow13 dump-flows br0 | grep priority=100')
    nombres = {}
    for sw in SWITCHES:                       # identificador OpenFlow (datapath id) -> nombre del conmutador
        dpid = sh(sw, 'ovs-vsctl get bridge br0 datapath_id').strip().strip('"')
        if dpid:
            nombres[dpid] = sw

    titulo('Resultado: paquetes del grupo multicast que llegaron a cada equipo')
    print(f'  {"Equipo":10} {"Papel":32} {"Tradicional":>12} {"SDN":>8}')
    for h, papel in EQUIPOS:
        print(f'  {h:10} {papel:32} {trad[h]:>12} {sdn[h]:>8}')
    titulo('Cómo lo hizo el controlador (red SDN)')
    print('  1. Suscripciones IGMP que aprendió (el reporte del receptor sube de conmutador en conmutador hasta el núcleo):')
    vistas = set()
    for linea in open(LOG, encoding='utf-8', errors='replace'):
        m = re.search(r'\[MC\] union sw=(\w+) grupo=(\S+) puerto=(\d+)', linea)
        if m and m.group(2) == GRUPO and (m.group(1), m.group(3)) not in vistas:   # solo el grupo del experimento
            vistas.add((m.group(1), m.group(3)))
            print(f'     {nombres.get(m.group(1), m.group(1)):24} anota al grupo {m.group(2)} en el puerto {m.group(3)}')
    print('\n  2. Regla que instaló en Switch-LAB2 (el flujo sale solo por el puerto del receptor):')
    for linea in reglas.splitlines():
        partes = [p for p in linea.split(', ') if p.split('=')[0].strip() in ('n_packets', 'priority') or 'nw_dst' in p
                  or 'actions' in p]
        print('   ', ', '.join(partes) if partes else linea.strip())

    print('\n  3. Descarte en Switch-Biblioteca, bloque sin receptores (el multicast que le llega no se reenvía):')
    for linea in descarte.splitlines():
        m = re.search(r'n_packets=(\d+)', linea)
        if m:
            print(f'     regla de descarte (prioridad 100): {m.group(1)} paquetes descartados')

    modo_autonomo(snooping=False)                 # deja la red como estaba
    print('\n  Listo. La red quedó otra vez en modo tradicional.')

    if '--sin-grafica' not in sys.argv:
        m_p = re.search(r'output:(\d+)', reglas)
        m_d = re.search(r'n_packets=(\d+)', descarte)
        archivo = grafica(trad, sdn, m_p.group(1) if m_p else '?', m_d.group(1) if m_d else '?')
        print(f'  Gráfica para el público: {archivo}')
        subprocess.Popen(['xdg-open', archivo], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    main()
