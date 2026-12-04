"""Standardised approach total (MAR20.4): SbM + DRC + RRAO, with the full drill-down, per bank and per desk.

IMA hook: the internal-models half of the engine (`frtb_engine.ima`) needs the standardised charge in two places,
and both are served from here without any dependency in the other direction:
- the SA requirement of every desk as a standalone portfolio (MAR11.8(2), MAR21.7(2)(b)): `standardised_by_desk`;
- the SA requirement of the desks that are out of model scope, and of all desks together for the comparison
  the supervisor asks for (MAR33.40): call `standardised_capital` on the filtered `SaPortfolio`
  (`SaPortfolio.for_desks`).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from ..core import RWA_MULTIPLIER, CapitalResult, Sensitivity
from .drc import DrcPosition, SecDrcPosition, drc_capital
from .rrao import RraoPosition, rrao_capital
from .sbm import DEFAULT_CONFIG, SbmConfig, sbm_capital


@dataclass(frozen=True)
class SaPortfolio:
    """Everything the standardised approach needs: sensitivities, default risk exposures and residual risk notionals."""

    sensitivities: tuple[Sensitivity, ...] = ()
    drc_non_securitisation: tuple[DrcPosition, ...] = ()
    drc_securitisation_non_ctp: tuple[SecDrcPosition, ...] = ()
    drc_securitisation_ctp: tuple[SecDrcPosition, ...] = ()
    rrao: tuple[RraoPosition, ...] = ()

    @property
    def desks(self) -> tuple[str, ...]:
        """Sorted names of every desk that holds anything."""
        groups = (self.sensitivities, self.drc_non_securitisation, self.drc_securitisation_non_ctp, self.drc_securitisation_ctp, self.rrao)
        return tuple(sorted({item.desk for group in groups for item in group}))

    def for_desks(self, desks: Iterable[str]) -> SaPortfolio:
        """The sub-portfolio held by the given desks."""
        keep = set(desks)

        def pick(items: tuple) -> tuple:
            return tuple(i for i in items if i.desk in keep)

        return SaPortfolio(
            pick(self.sensitivities),
            pick(self.drc_non_securitisation),
            pick(self.drc_securitisation_non_ctp),
            pick(self.drc_securitisation_ctp),
            pick(self.rrao),
        )


def standardised_capital(portfolio: SaPortfolio, config: SbmConfig = DEFAULT_CONFIG) -> CapitalResult:
    """SA capital = SbM + DRC + RRAO (MAR20.4); RWA = 12.5 x capital (MAR20.1)."""
    sbm = sbm_capital(portfolio.sensitivities, config)
    drc = drc_capital(portfolio.drc_non_securitisation, portfolio.drc_securitisation_non_ctp, portfolio.drc_securitisation_ctp)
    rrao = rrao_capital(portfolio.rrao)
    capital = sbm.capital + drc.capital + rrao.capital
    return CapitalResult(capital, RWA_MULTIPLIER * capital, sbm, drc, rrao)


def standardised_by_desk(portfolio: SaPortfolio, config: SbmConfig = DEFAULT_CONFIG) -> dict[str, CapitalResult]:
    """SA capital of each desk as a standalone regulatory portfolio (MAR11.8(2), MAR21.7(2)(b))."""
    return {desk: standardised_capital(portfolio.for_desks([desk]), config) for desk in portfolio.desks}
