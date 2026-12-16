"""python -m client [--data-dir PATH] [--headless] [--once]."""
import argparse
import signal
import sys
from client.agent import Agent
from client.instance import AlreadyRunning, SingleInstance
from client.state import default_data_dir


def open_notice(root, agent, data_dir):
    try:
        from common.notice_window import show_notice
        from client.config_ui import client_probe
        from client.support import load_contact
        show_notice(root, lambda: client_probe(agent), audience='store',
                    contact_fn=lambda: load_contact(data_dir))
    except Exception:
        pass  # The notice is optional; the client keeps working without it.


ALREADY_OPEN = ('O TracerTransfer já está aberto neste computador.\n\n'
                'Procure o ícone dele perto do relógio do Windows (clique na setinha ^ se não aparecer).\n\n'
                'Se não encontrar o ícone, reinicie o computador.')


def warn_already_open():
    import ctypes
    MB_ICONINFORMATION, MB_SETFOREGROUND, MB_TOPMOST = 0x40, 0x10000, 0x40000
    ctypes.windll.user32.MessageBoxW(None, ALREADY_OPEN, 'TracerTransfer',
                                     MB_ICONINFORMATION | MB_SETFOREGROUND | MB_TOPMOST)


def main(argv=None):
    parser = argparse.ArgumentParser(description='TracerTransfer Windows client')
    parser.add_argument('--data-dir', default=str(default_data_dir()))
    parser.add_argument('--headless', action='store_true')
    parser.add_argument('--background', action='store_true', help='Abre na bandeja, sem manter janela visível.')
    parser.add_argument('--once', action='store_true', help='Uma observação/envio; estabilidade ainda exige duas rodadas.')
    parser.add_argument('--apply-update', metavar='REQUEST_DIR', help='Modo interno: aplica solicitação assinada e encerra.')
    args = parser.parse_args(argv)
    if args.apply_update:
        from updates.windows import client_update_main
        return client_update_main(args.apply_update)
    try:
        instance = SingleInstance(args.data_dir)
    except AlreadyRunning as exc:
        if args.headless or args.once:
            if sys.stderr is not None:
                print(exc, file=sys.stderr)
        elif not args.background:  # Windows login must not interrupt the operator.
            warn_already_open()
        return 1
    with instance:
        agent = Agent(args.data_dir)
        from updates.runtime import installed_client
        agent.auto_update = installed_client(args.data_dir, once=args.once)
        def stop(*_):
            agent.stop_event.set()
        signal.signal(signal.SIGINT, stop)
        signal.signal(signal.SIGTERM, stop)
        try:
            if args.once:
                print(agent.run_once().to_json())
            elif args.headless:
                agent.run()
            else:
                from client import config_ui
                if agent.auto_update:  # Only the installed default profile.
                    service = config_ui.ConfigurationService(agent.data_dir)
                    config_ui.ensure_default_startup(service)
                    config_ui.sync_startup_state(service)
                ui = config_ui.ClientUI(agent)
                if args.background:
                    ui.root.after(500, ui.hide)
                    ui.root.after(600, lambda: open_notice(ui.root, agent, args.data_dir))
                ui.run()
        finally:
            agent.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
