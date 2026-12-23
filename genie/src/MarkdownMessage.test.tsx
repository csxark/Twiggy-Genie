import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MarkdownMessage } from './MarkdownMessage'
import { removeRestaurantTables } from './markdown'

describe('MarkdownMessage', () => {
  it('renders formatted prose and GFM tables', () => {
    render(<MarkdownMessage>{'**Hello**\n\n| Dish | Price |\n| --- | ---: |\n| Dosa | ₹90 |'}</MarkdownMessage>)
    expect(screen.getByText('Hello').tagName).toBe('STRONG')
    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.getByRole('cell', { name: 'Dosa' })).toBeInTheDocument()
  })
  it('removes restaurant tables while keeping the assistant summary', () => {
    expect(removeRestaurantTables('Try these places.\n\n| Name | Rating |\n| --- | --- |\n| Cafe | 4.5 |\n\nThey match your budget.')).toBe('Try these places.\n\nThey match your budget.')
  })
  it('does not render unsafe links', () => {
    const { container } = render(<MarkdownMessage>{'[unsafe](javascript:alert(1)) and [safe](https://example.com)'}</MarkdownMessage>)
    expect(container.querySelector('a[href^="javascript:"]')).toBeNull()
    expect(screen.getByRole('link', { name: 'safe' })).toHaveAttribute('rel', 'noopener noreferrer nofollow')
  })
})
