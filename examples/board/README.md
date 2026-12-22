# Fictional product campaign

This directory contains a reproducible example for the [creative board](../../docs/board.md). Driftloom and both markets are fictional. Six original product studies were generated with OpenAI ImageGen for this repository. They depict an imagined commuter bag in studio, bicycle, close-up and flat-lay scenes. No real-person endorsement or performance is implied. The delivery series and structured observations are scripted test inputs. The images are square preview artwork. The placement name illustrates how a creative can carry a placement assignment. This demonstration does not certify platform readiness.

Run `python examples/board/build.py` to rebuild the metadata, the daily rows and the two-campaign example in `groups.csv` from the supplied artwork. Run `python kit.py board --output private/example.html` to make a fresh standalone report. No model credentials are required. The script uses a fixed random seed to make the example repeatable.
