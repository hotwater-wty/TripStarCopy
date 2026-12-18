// 预算派生与总额规整
import type { Budget, DayPlan, TripPlan } from '@/types'
import { roundAmount, toAmountNumber } from '@/utils/format'

export type BudgetItemType = 'attraction' | 'hotel' | 'meal' | 'transport'

export interface BudgetItem {
  id: string
  type: BudgetItemType
  dayIndex: number
  dayNumber: number
  name: string
  amount: number
  sourceIndex?: number
}

/** 按当前行程内容重算预算总额（交通总额可被覆盖）。 */
export const recalculateBudgetTotals = (plan: TripPlan, transportationOverride?: number): void => {
  let attractionTotal = 0
  let hotelTotal = 0
  let mealTotal = 0

  plan.days.forEach((day) => {
    day.attractions.forEach((attraction) => {
      attractionTotal += toAmountNumber(attraction.ticket_price)
    })
    if (day.hotel) hotelTotal += toAmountNumber(day.hotel.estimated_cost)
    day.meals.forEach((meal) => {
      mealTotal += toAmountNumber(meal.estimated_cost)
    })
  })

  const transportationTotal = roundAmount(
    transportationOverride ?? toAmountNumber(plan.budget?.total_transportation)
  )

  plan.budget = {
    total_attractions: roundAmount(attractionTotal),
    total_hotels: roundAmount(hotelTotal),
    total_meals: roundAmount(mealTotal),
    total_transportation: transportationTotal,
    total_inter_city_transport: plan.budget?.total_inter_city_transport ?? 0,
    total: roundAmount(attractionTotal + hotelTotal + mealTotal + transportationTotal),
  }
}

/** 从行程派生预算明细行（门票 / 酒店 / 餐饮 / 交通均摊）。 */
export const buildBudgetItems = (
  plan: TripPlan,
  mealLabel: (type: string) => string
): BudgetItem[] => {
  const items: BudgetItem[] = []

  plan.days.forEach((day: DayPlan, dayIndex: number) => {
    const dayNumber = dayIndex + 1

    day.attractions.forEach((attraction, attractionIndex) => {
      const amount = roundAmount(toAmountNumber(attraction.ticket_price))
      if (amount <= 0) return
      items.push({
        id: `attraction-${dayIndex}-${attractionIndex}`,
        type: 'attraction',
        dayIndex,
        dayNumber,
        name: attraction.name,
        amount,
        sourceIndex: attractionIndex,
      })
    })

    if (day.hotel) {
      const amount = roundAmount(toAmountNumber(day.hotel.estimated_cost))
      if (amount > 0) {
        items.push({
          id: `hotel-${dayIndex}`,
          type: 'hotel',
          dayIndex,
          dayNumber,
          name: day.hotel.name,
          amount,
        })
      }
    }

    day.meals.forEach((meal, mealIndex) => {
      const amount = roundAmount(toAmountNumber(meal.estimated_cost))
      if (amount <= 0) return
      items.push({
        id: `meal-${dayIndex}-${mealIndex}`,
        type: 'meal',
        dayIndex,
        dayNumber,
        name: `${mealLabel(meal.type)} · ${meal.name}`,
        amount,
        sourceIndex: mealIndex,
      })
    })
  })

  const transportTotal = roundAmount(toAmountNumber(plan.budget?.total_transportation))
  const transportDays = plan.days
    .map((day, dayIndex) => ({ day, dayIndex }))
    .filter(({ day }) => Boolean(day.transportation && day.transportation.trim()))

  if (transportTotal > 0 && transportDays.length > 0) {
    const avg = roundAmount(transportTotal / transportDays.length)
    let remaining = transportTotal
    transportDays.forEach(({ day, dayIndex }, index) => {
      const amount = index === transportDays.length - 1 ? remaining : Math.min(avg, remaining)
      remaining = roundAmount(remaining - amount)
      items.push({
        id: `transport-${dayIndex}`,
        type: 'transport',
        dayIndex,
        dayNumber: dayIndex + 1,
        name: day.transportation,
        amount: roundAmount(amount),
      })
    })
  }

  return items
}

export const budgetTotalOf = (budget: Budget | null | undefined): number => {
  if (!budget) return 0
  return roundAmount(toAmountNumber(budget.total) || 0)
}
