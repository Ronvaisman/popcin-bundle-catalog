# PopCin Bundle Catalog

PopCin for iPhone and Apple TV reads `catalog-v1.json`. It contains catalog IDs, release dates, artwork paths, and editorial watch orders. Each app ships a copy for first launch offline.

## Updating the catalog

Edit an order or a bundle in a pull request. A title key records the kind as well as the TMDB ID. An order's first entry in the `orders` array is the default order in the apps. Within an order, a nonempty `optionalReason` marks optional context. Use `seasonNote` to describe the relevant seasons or episodes without adding more covers.

The daily workflow refreshes metadata from TMDB. Only bundles with `autoCollection` enabled can gain films automatically. Add TMDB film IDs to `excludeCollectionTitles` to keep them out of the release order. An editor can set an official dated override with `releaseDateOverride`; review the override when the studio announces a change. Add crossovers and TV shows to their curated orders by editing the catalog.

Run `python3 refresh.py --check` before merging. The **Bundle catalog** workflow can be dispatched manually after an edit. The refresh step uses the repository's encrypted `TMDB_API_KEY` secret.

## Editorial references

- [Toy Story 5](https://www.pixar.com/toy-story-5) and [Avatar sequels](https://www.avatar.com/movies/)
- [Dutton family watch order](https://www.paramountplus.com/sneak-peak/dutton-story-viewing-order-guide/)
- [The Walking Dead universe](https://www.amc.com/blogs/every-season-of-the-walking-dead-series-will-be-available-for-the-first-time-ever-on-amc-january-7--1076213)
- [Strange New Worlds](https://www.startrek.com/en-un/series/star-trek-strange-new-worlds)
- [Andor](https://www.starwars.com/news/andor-is-here) and [The Mandalorian and Grogu](https://www.starwars.com/films/star-wars-the-mandalorian-and-grogu)
- [El Camino](https://www.sonypictures.com/movies/elcaminoabreakingbadmovie) and [Better Call Saul](https://www.netflix.com/title/80021955/)
- [Avengers: Doomsday](https://movies.disney.com/avengers-doomsday) and [Loki](https://thewaltdisneycompany.com/news/loki-premiere-disney-marvel-studios/)
- [The Punisher](https://www.disneyplus.com/browse/entity-bbe154ae-af21-49dd-8129-90077e61c991) and [Frank Castle in Spider-Man: Brand New Day](https://www.netflix.com/tudum/articles/jon-bernthal-movies-series)
- [TMDB collection metadata](https://developer.themoviedb.org/reference/collection-details)
