"""Download the models of the recognisers (core/faces, core/objects) into
the user's cache, each checked against its fingerprint."""

from photospaces.core.faces import MODELS as FACES
from photospaces.core.objects import CLASSIFIER
from photospaces.core.recognition import fetch_models, missing_models, models_dir

if __name__ == "__main__":
    folder, models = models_dir(), FACES + (CLASSIFIER,)
    if not missing_models(folder, models):
        print("Modèles déjà là :", folder)
    else:
        fetch_models(folder, models, progress=lambda done, total: print(f"\r{done * 100 // total} %", end=""))
        print("\nModèles téléchargés :", folder)
