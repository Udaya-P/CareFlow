const rupees = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
})

export const formatFee = (fee: string) => rupees.format(Number(fee))

export const doctorName = (doctor: { name: string }) => `Dr. ${doctor.name}`
