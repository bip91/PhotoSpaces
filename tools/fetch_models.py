"""Download the face models (core/faces.MODELS, 38 MB) into the user's
cache, each checked against its fingerprint."""

from photospaces.core.faces import fetch_models, missing_models, models_dir

if __name__ == "__main__":
    folder = models_dir()
    if not missing_models(folder):
        print("Modèles déjà là :", folder)
    else:
        fetch_models(folder, progress=lambda done, total: print(f"\r{done * 100 // total} %", end=""))
        print("\nModèles téléchargés :", folder)
