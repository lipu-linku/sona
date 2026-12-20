from grist import Grist
from nocodb_pull import main

if __name__ == "__main__":
    main(Grist.from_env)
