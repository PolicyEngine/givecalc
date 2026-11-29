import numpy as np
import pandas as pd
from policyengine_us import Simulation

from givecalc.constants import CURRENT_YEAR
from givecalc.core.simulation import create_donation_simulation


def get_year_from_situation(situation):
    """Extract the tax year from a situation dictionary."""
    # The year is stored in the axes period
    axes = situation.get("axes", [[]])
    if axes and axes[0]:
        return axes[0][0].get("period", CURRENT_YEAR)
    return CURRENT_YEAR


def _premium_tax_credit(simulation, year):
    """The premium tax credit, by household.

    From 2.154, policyengine-us counts the credit in household_tax (as a
    refundable credit) and in household_net_income. It assumes every
    eligible tax unit enrolls in Marketplace coverage and has no offer of
    employer coverage, and GiveCalc asks about neither, so GiveCalc leaves
    the credit out of net tax and net income, as it did before 2.154. A
    gift does not change the credit, which depends on AGI, so savings are
    the same either way.
    """
    return simulation.calculate(
        "premium_tax_credit_in_force", year, map_to="household"
    )


def calculate_donation_metrics(situation, donation_amount):
    """
    Calculate baseline metrics with specified donation.

    Args:
        situation (dict): Base situation dictionary
        donation_amount (float): Donation amount

    Returns:
        dict: Dictionary containing baseline metrics
    """
    year = get_year_from_situation(situation)
    baseline_simulation = create_donation_simulation(
        situation=situation, donation_amount=donation_amount
    )
    benefits = baseline_simulation.calculate(
        "household_benefits", year, map_to="household"
    )
    premium_tax_credit = _premium_tax_credit(baseline_simulation, year)
    return {
        "baseline_income_tax": baseline_simulation.calculate(
            "household_tax", year, map_to="household"
        )
        - benefits
        + premium_tax_credit,
        "baseline_net_income": baseline_simulation.calculate(
            "household_net_income", year, map_to="household"
        )
        - premium_tax_credit,
        # Market income and benefits end a wizard household's donation
        # curve (see givecalc.core.household.household_gross_income).
        "household_market_income": baseline_simulation.calculate(
            "household_market_income", year, map_to="household"
        ),
        "household_benefits": benefits,
    }


def calculate_donation_effects(situation):
    """
    Calculate the effects of varying donation amounts.

    Args:
        situation (dict): Base situation dictionary

    Returns:
        pandas.DataFrame: DataFrame containing donation effects
    """
    year = get_year_from_situation(situation)
    simulation = Simulation(situation=situation)
    # Note: We add this as a column to enable non-cash donations in the future.
    donation_column = "charitable_cash_donations"
    # Use tax_unit for donations (where deductions are claimed) instead of household
    # Person-level variable without aggregation formula doesn't map properly to household
    donations = simulation.calculate(
        donation_column, period=year, map_to="tax_unit"
    )

    income_tax_by_donation = (
        simulation.calculate("household_tax", period=year, map_to="household")
        - simulation.calculate(
            "household_benefits", period=year, map_to="household"
        )
        + _premium_tax_credit(simulation, year)
    )

    return create_donation_dataframe(
        donations, income_tax_by_donation, donation_column
    )


def create_donation_dataframe(
    donations, income_tax_by_donation, donation_column
):
    """
    Create a DataFrame with donation effects analysis.

    Args:
        donations (numpy.ndarray): Array of donation amounts
        income_tax_by_donation (numpy.ndarray): Array of income tax amounts
        donation_column (str): Name of donation column

    Returns:
        pandas.DataFrame: DataFrame with analysis results
    """
    df = pd.DataFrame(
        {
            donation_column: donations,
            "income_tax": income_tax_by_donation,
        }
    )

    df["income_tax_after_donations"] = df.income_tax
    df["marginal_savings"] = -np.gradient(
        df.income_tax_after_donations
    ) / np.gradient(df[donation_column])

    return df
