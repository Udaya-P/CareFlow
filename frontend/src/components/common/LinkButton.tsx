import { Link, type LinkProps } from 'react-router'
import { buttonClass, type ButtonSize, type ButtonVariant } from './buttonStyles'

interface Props extends LinkProps {
  variant?: ButtonVariant
  size?: ButtonSize
}

export default function LinkButton({ variant, size, className = '', ...props }: Props) {
  return <Link className={`${buttonClass(variant, size)} ${className}`} {...props} />
}
