#!/usr/bin/env python
# coding: utf-8

# In[ ]:


from statistics import mean  # Import mean to use in the function

def get_square_mean(*args):
    """Return the mean of the squares of the given numbers."""
    square_list = [x**2 for x in args]   # List comprehension
    return mean(square_list)

