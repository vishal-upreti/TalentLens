"""Command-line administration for TalentLens."""
import argparse
import os
from app import create_app
from demo import seed_demo
from security import create_invite
from semantic import MODEL_ID,REVISION,embedding


def main():
    parser=argparse.ArgumentParser(description="TalentLens administration")
    cmds=parser.add_subparsers(dest="command",required=True)
    cmds.add_parser("init",help="Create the database")
    cmds.add_parser("invite",help="Generate a one-use recruiter invitation")
    cmds.add_parser("model-check",help="Run real local model inference")
    demo=cmds.add_parser("demo",help="Install fictional local demo data")
    demo.add_argument("--reset-passwords",action="store_true")
    demo.add_argument("--baseline",action="store_true",help="Use baseline mode for new sample openings")
    args=parser.parse_args()
    if args.command=="model-check":
        vector=embedding("build reliable web applications")
        print(f"{MODEL_ID} at {REVISION}: {len(vector)} dimensions, CPU inference OK.")
        return
    with create_app().app_context():
        if args.command=="invite":
            print("Recruiter invitation (single use, 24 hours):",create_invite())
        elif args.command=="demo":
            if os.getenv("TALENTLENS_ENV")=="production":
                parser.exit(1,"Use a local instance for fictional demo accounts.\n")
            passwords=seed_demo(args.reset_passwords,args.baseline)
            if passwords:
                print("Save these generated local demo credentials.")
                for email,password in passwords.items():
                    print(email," ",password)
            else:
                print("Demo already installed. Use manage.py demo --reset-passwords for new passwords.")
        else:
            print("Database ready.")


if __name__=="__main__":
    main()
